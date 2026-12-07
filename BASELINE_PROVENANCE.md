# Baseline provenance and how to apply the archive

The supplied candidate archive was reconstructed from the `xp-libs-analytics 0.5.0` source
archive emitted by successful GitHub Release workflow `43354349803`. The
corresponding GitHub SHA was `2d08573b72adcbe01daa9a17b495f0c0f4db84fd`.
That archive is source material, **not** a `.git` clone. The 0.5.0 sdist intentionally
excluded large `docs/evidence/` files, and those historical evidence files
were not provided in the archive. Do **not** delete them when applying these changes in
your actual local checkout. Use the patch file bundled alongside this ZIP.

Run `git apply --check XP_ANALYTICS_0_6_CHANGESET.patch` in the up-to-date
checkout at the matching base commit, then apply. Review the diff, test, and
follow `CODEX_FINAL_VERIFICATION.md` before release.

The Codex PR applies `XP_LIBS_ANALYTICS_0_6_OO_FROM_MAIN.patch` to the actual
Git checkout at that exact baseline. All 34 tracked historical evidence files
and the complete commit ancestry are retained. New execution evidence has
distinct versioned filenames. See `VERIFICATION_REPORT.md` for current results.
