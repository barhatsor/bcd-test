# bcd-test

Runs web feature tests in real desktop Safari (stable) and Safari Technology Preview on GitHub's macOS runners, driven by `safaridriver`, with every feature flag at its default.

- `collect` runs all generated tests of [mdn-bcd-collector](https://github.com/openwebdocs/mdn-bcd-collector) (pinned commit) against a copy of its server inside the runner. Results stay in this repository's artifacts; nothing is sent to the public collector.
- `checks` runs a JSON list of `{key, name, js}` checks, where `js` is the body of an async function that returns `true`, `false` or an explanation. See `scripts/page.html` for the helpers it can use (`t.url`, `t.hits`, `t.click`, `t.drag`, ...).

Every result file has an `environment` block with the exact Safari, WebKit and macOS builds, read from the installed files.
