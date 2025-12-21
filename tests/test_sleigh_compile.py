"""Verify that all Adreno SLEIGH variants compile cleanly with `sleigh -a`."""

import subprocess


def test_sleigh_compiles_cleanly(ghidra_install_dir, sleigh_languages_dir):
    """sleigh -a data/languages must exit 0 with no errors."""
    result = subprocess.run(
        [
            str(ghidra_install_dir / "support" / "sleigh"),
            "-a",
            str(sleigh_languages_dir),
        ],
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, (
        "sleigh -a failed:\n"
        f"STDOUT:\n{result.stdout}\n"
        f"STDERR:\n{result.stderr}"
    )
    # "N language(s) successfully compiled" appears on success.
    assert "successfully compiled" in result.stdout, (
        f"sleigh -a produced no success line.\nSTDOUT:\n{result.stdout}"
    )


def test_all_six_variants_compile(ghidra_install_dir, sleigh_languages_dir):
    """All six Adreno variants must be present in the success summary."""
    result = subprocess.run(
        [
            str(ghidra_install_dir / "support" / "sleigh"),
            "-a",
            str(sleigh_languages_dir),
        ],
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0
    # sleigh -a emits one "Compiling ..." line per slaspec.
    for variant in ("a3xx", "a4xx", "a5xx", "a6xx", "a7xx", "a8xx"):
        spec = f"adreno_{variant}.slaspec"
        assert spec in result.stdout, (
            f"{spec} did not appear in sleigh -a output:\n{result.stdout}"
        )
