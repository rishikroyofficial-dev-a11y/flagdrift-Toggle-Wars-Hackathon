from flagdrift.diff import Drift, FlagValue
from flagdrift.report import to_markdown


def test_no_drift_message():
    out = to_markdown(["Staging", "Production"], [])
    assert "No drift across Staging, Production" in out


def test_markdown_table_shape_and_escaping():
    d = Drift(
        feature="promo",
        values={"Staging": FlagValue(True, "a|b"), "Production": None},
        reasons=["missing", "value"],
    )
    out = to_markdown(["Staging", "Production"], [d])
    lines = out.strip().splitlines()
    table = [l for l in lines if l.startswith("|")]
    assert table[0] == "| Feature | Staging | Production | Why |"
    assert table[1] == "| --- | --- | --- | --- |"
    assert "a\\|b" in table[2]
    assert "_missing_" in table[2]
    assert "1 flag(s) differ" in out
