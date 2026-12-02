# Releasing

How a release of this integration is cut. HACS and the Home Assistant
Marketplace offer the newest GitHub release, so a version is public once its
release exists and can only be fixed by a new version.

1. Run `poetry poe test`, `poetry poe lint` and `poetry poe check`. Push
   `main` and wait for CI to pass on that exact commit. CI runs the tests on
   the oldest supported Home Assistant (2025.11) and the current one, and
   runs the HACS and hassfest checks.
2. Bump `version` in `custom_components/nightstand/manifest.json` and in
   `pyproject.toml`.
3. Add `## [<version>] - <date>` at the top of `CHANGELOG.md`: a
   one-sentence summary on its own line, then `### Fixes`, `### Changed` or
   `### Added` bullets. Credit work from another GitHub account by handle
   (`By @handle`). State the minimum Nightstand and Home Assistant versions,
   matching the README. End with one line,
   `Checked on: <Home Assistant version and Pod>, <what was exercised>, <nights>.`
   Wrap bullets with a two-space indent and keep every other paragraph on
   one line; step 6 relies on that.
4. Commit all of it as `build: release <version>`. It is the last commit
   before the tag.
5. Tag and push by name, never with `--tags`:
   `git tag -a v<version> -m "v<version>"`, then
   `git push origin main v<version>`. Wait for CI to pass on that commit
   (`gh run watch --exit-status`) before the next step.
6. Create the GitHub release from that CHANGELOG section. The command
   prints the section with wrapped bullets joined, since GitHub shows every
   newline in release notes as a line break:

   ```bash
   v=<version>
   awk -v v="$v" '/^## \[/{p=index($0,"## ["v"]")==1;next} p{if(sub(/^  /," "))printf "%s",$0;else printf "%s%s",(n++?"\n":""),$0} END{print ""}' CHANGELOG.md > /tmp/notes.md
   gh release create "v$v" -R LTimothy/hass-nightstand --title "v$v" --notes-file /tmp/notes.md
   ```

   Read `/tmp/notes.md` before creating the release. To correct a published
   entry, fix `CHANGELOG.md` and run `gh release edit` with the same notes
   file.
