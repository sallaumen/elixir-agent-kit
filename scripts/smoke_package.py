#!/usr/bin/env python3
"""Install an actual Hex tarball, including upgrade from the last stable Git tag."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import threading
from urllib.parse import unquote


parser = argparse.ArgumentParser()
parser.add_argument("archive", type=Path)
parser.add_argument("--previous-tag", default="v1.2.2")
args = parser.parse_args()
archive = args.archive.resolve()
with tarfile.open(archive) as outer:
    metadata = outer.extractfile("metadata.config").read().decode()
    version = re.search(r'{<<"version">>,\s*<<"([^"\n]+)">>}', metadata).group(1)
    with tarfile.open(fileobj=io.BytesIO(outer.extractfile("contents.tar.gz").read())) as inner:
        contents = {file.name: inner.extractfile(file).read() for file in inner if file.isfile()}

pointers = {".agents/skills/elixir-agent-kit/SKILL.md", ".claude/skills/elixir-agent-kit/SKILL.md"}
owned = pointers | {".elixir-agent-kit/START.md", ".elixir-agent-kit/state.tsv", ".elixir-agent-kit/plans/.gitignore"}
user_files = {
    "AGENTS.md": b"# Local agents\nKeep these instructions.\n",
    "CLAUDE.md": b"# Local Claude instructions\nKeep these instructions too.\n",
    ".agents/skills/local/SKILL.md": b"Local skill\n",
    ".elixir-agent-kit/plans/local.md": b"Local plan\n",
    ".gitignore": b"/build-output/\n",
}
deps_path = Path("vendor/deps (shared)")
hex_source = f'"== {version}", repo: "kit_smoke"'
previous_source = f'git: "https://github.com/sallaumen/elixir-agent-kit.git", tag: "{args.previous_tag}"'


def run(root, *command, expected=0, env_name="dev"):
    result = subprocess.run(command, cwd=root, env=dict(env, MIX_ENV=env_name), text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if result.returncode != expected:
        raise SystemExit(f"Failed: {' '.join(command)} (exit {result.returncode})\n{result.stdout}")
    return result.stdout


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*")
            if p.is_file() and root / deps_path not in p.parents and root / "_build" not in p.parents}


def write_project(root, source):
    (root / "mix.exs").write_text(f'''defmodule PackageSmoke.MixProject do
  use Mix.Project
  def project do
    [app: :kit_package_smoke, version: "0.0.0", elixir: "~> 1.15",
     deps_path: "{deps_path}",
     elixir_agent_kit: [agents: [:codex, :claude, :generic], skills: :all],
     deps: [{{:elixir_agent_kit, {source}, only: [:dev, :test], runtime: false}}]]
  end
end
''')


def initialize_consumer(root, source):
    root.mkdir()
    write_project(root, source)
    for name, content in user_files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    run(root, "mix", "deps.get")


def without_block(data):
    return re.sub(rb"<!-- elixir-agent-kit:start -->\n.*?<!-- elixir-agent-kit:end -->\n?", b"", data, flags=re.S)


def local_content(root):
    return {name: without_block((root / name).read_bytes()) if name in {"AGENTS.md", "CLAUDE.md"}
            else (root / name).read_bytes() for name in user_files}


def verify_artifact(root):
    dep = root / deps_path / "elixir_agent_kit"
    assert '"kit_smoke"' in (root / "mix.lock").read_text(), "not locked to the local Hex registry"
    assert not (dep / ".git").exists(), "still using a Git dependency"
    assert not any(name.startswith("evals/") for name in contents), "evaluation answers shipped in the archive"
    assert f"version\t{version}\n" in (root / ".elixir-agent-kit/state.tsv").read_text()
    for name, data in contents.items():
        assert (dep / name).read_bytes() == data, name
    library = dep / "priv/library"
    for name in [".elixir-agent-kit/START.md", *sorted(pointers)]:
        index = root / name
        text = index.read_text()
        rows = re.findall(r"^\| \[([^\]]+)\]", text, re.MULTILINE)
        catalog = {p.parent.name for p in library.glob("skills/*/SKILL.md")}
        assert set(rows) == catalog, (name, rows)
        links = re.findall(r'\]\(([^)]+)\)', text)
        assert any(target.endswith("/CONTRACT.md") for target in links), name
        for target in links:
            destination = Path(unquote(target.split('#', 1)[0]))
            resolved = (index.parent / destination).resolve()
            assert not destination.is_absolute() and library.resolve() in resolved.parents, (name, target)
            assert resolved.is_file(), (name, target)
            assert contents[resolved.relative_to(dep.resolve()).as_posix()] == resolved.read_bytes(), target
    assert "\n@AGENTS.md\n" in (root / "CLAUDE.md").read_text()
    assert not (root / ".elixir-agent-kit/library").exists()


def install(root, preserved):
    before = snapshot(root)
    run(root, "mix", "agent_kit.install", "--dry-run")
    assert snapshot(root) == before, "dry run wrote files"
    run(root, "mix", "agent_kit.install")
    run(root, "mix", "agent_kit.check")
    verify_artifact(root)
    assert local_content(root) == preserved, "local content changed"
    installed = snapshot(root)
    assert set(installed) == set(user_files) | owned | {"mix.exs", "mix.lock"}, set(installed)
    assert "no changes needed" in run(root, "mix", "agent_kit.install")
    assert snapshot(root) == installed, "second install changed files"
    return {name: installed[name] for name in owned}


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


with tempfile.TemporaryDirectory(prefix="eak-package-") as tmp:
    base = Path(tmp)
    env = dict(os.environ, HEX_HOME=str(base / "hex"))
    public = base / "registry"
    (public / "tarballs").mkdir(parents=True)
    shutil.copyfile(archive, public / "tarballs" / f"elixir_agent_kit-{version}.tar")
    key = base / "private.pem"
    run(base, "openssl", "genrsa", "-out", str(key), "2048")
    run(base, "mix", "hex.registry", "build", str(public), "--name=kit_smoke", f"--private-key={key}")
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=public)) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            run(base, "mix", "hex.repo", "add", "kit_smoke", f"http://127.0.0.1:{server.server_port}",
                f"--public-key={public / 'public_key'}")
            clean = base / "clean consumer"
            initialize_consumer(clean, hex_source)
            run(clean, "mix", "agent_kit.check", expected=1)
            clean_files = install(clean, user_files)
            run(clean, "mix", "agent_kit.check", env_name="test")
            run(clean, "mix", "compile", "--warnings-as-errors", env_name="prod")
            assert "elixir_agent_kit" not in run(clean, "mix", "deps", env_name="prod")
            run(clean, "mix", "agent_kit.uninstall")
            assert snapshot(clean) == {**user_files, **{name: (clean / name).read_bytes() for name in ("mix.exs", "mix.lock")}}
            print(f"OK: clean Hex {version} install from actual archive, relative links, preservation, repeat and uninstall.", flush=True)

            upgraded = base / "upgrade consumer"
            initialize_consumer(upgraded, previous_source)
            run(upgraded, "mix", "agent_kit.install")
            run(upgraded, "mix", "agent_kit.check")
            # Older installers can add a separator outside their managed block;
            # it now belongs to the user, as does any subsequent local edit.
            with (upgraded / "AGENTS.md").open("ab") as out:
                out.write(b"\n# New local rule\nNo final newline here.")
            preserved = local_content(upgraded)
            for name, data in user_files.items():
                assert data in preserved[name], name
            write_project(upgraded, hex_source)
            run(upgraded, "mix", "deps.update", "elixir_agent_kit")
            upgraded_files = install(upgraded, preserved)
            assert upgraded_files == clean_files, "upgraded managed files differ from clean installation"
            run(upgraded, "mix", "agent_kit.uninstall")
            assert snapshot(upgraded) == {**preserved, **{name: (upgraded / name).read_bytes() for name in ("mix.exs", "mix.lock")}}
            print(f"OK: {args.previous_tag} Git install -> Hex {version}, matching managed files, local edits preserved, repeat and uninstall.")
        finally:
            server.shutdown()
            thread.join()
