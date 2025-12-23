import runpy

def test_module_entrypoint_runs_without_crash(monkeypatch):
    # Prevent your CLI from entering an infinite loop if it does.
    # If cli_orange.main.main() reads input(), fake it.
    monkeypatch.setattr("builtins.input", lambda *args, **kwargs: "0")

    # run `python -m cli_orange` equivalent
    runpy.run_module("cli_orange", run_name="__main__")
