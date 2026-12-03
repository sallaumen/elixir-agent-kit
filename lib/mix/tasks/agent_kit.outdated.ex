defmodule Mix.Tasks.AgentKit.Outdated do
  use Mix.Task
  @shortdoc "Query public release tags without updating the project"
  @moduledoc """
  Query stable vX.Y.Z tags in the official Git repository. Requires Git and network
  access; no token is required. Reports the loaded package version, not snapshot
  integrity. The lookup checks Git tags even for Hex dependencies. When a newer
  tag exists, the task prints upgrade steps for the dependency source in your
  Mix project. Use `mix agent_kit.check` for local installation drift.

      mix agent_kit.outdated
      mix agent_kit.outdated --check

  `--check` exits nonzero when a newer stable tag exists. Network failures always
  fail, never report up-to-date. No files, dependencies or applications are changed.
  """
  @impl true
  def run(args) do
    {opts, rest, invalid} = OptionParser.parse(args, strict: [check: :boolean])
    if rest != [] or invalid != [], do: Mix.raise("Expected only --check")

    case ElixirAgentKit.Releases.latest() do
      {:ok, latest} ->
        current = ElixirAgentKit.version()
        Mix.shell().info("Elixir Agent Kit: loaded #{current}; latest stable tag #{latest}.")

        if Version.compare(latest, current) == :gt do
          Mix.shell().info(upgrade_steps(Mix.Project.deps_scms()[:elixir_agent_kit], latest))

          if opts[:check], do: Mix.raise("A newer Elixir Agent Kit release is available")
        end

      {:error, reason} ->
        Mix.raise("Cannot determine latest release (#{reason}); freshness is unknown.")
    end
  end

  @doc false
  def upgrade_steps(scm, latest) do
    source_step =
      case scm do
        Hex.SCM ->
          "Confirm #{latest} is published in your Hex registry. If it is missing, wait for publication. " <>
            "Once published, keep the requirement in mix.exs if it allows #{latest}, or adjust it to allow that version."

        Mix.SCM.Git ->
          ~s(In the Git dependency in mix.exs, set tag: "v#{latest}", replacing any ref or branch pin.)

        _ ->
          "Update the source of your elixir_agent_kit dependency to #{latest}."
      end

    """
    #{source_step}
    Review the release and run
      mix deps.update elixir_agent_kit
      mix agent_kit.sync --dry-run
    Inspect the proposed changes before running
      mix agent_kit.sync
      mix agent_kit.check
    """
  end
end
