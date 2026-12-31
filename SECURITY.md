# Security

## Reporting

Email security@sigrix.io with what you found and how to reproduce it. Do not
open a public issue for a vulnerability. You will get an acknowledgement
within three working days.

## What `bailey doctor` does

`bailey doctor` reads this machine only. It opens an in-memory SQLite
database, binds a free port on 127.0.0.1 and closes it at once, and looks for
`uv` and `npx` on the path. It makes no network call, writes no file, and
prints no environment variable.

## What Bailey holds

These are the rules Bailey is built to, so a report that one is broken is
welcome:

- AI and tool keys are kept on your machine, in the operating system's keychain,
  or in an encrypted file where there is none, and are never part of a solution
  package, which names keys and never holds them.
- The local server listens on 127.0.0.1 only (in the Docker image, on the
  container's own address), and every request beyond the page and its static
  files carries a token the page received when the app started, because any web
  page you visit can reach a loopback port.
- A tool that changes something asks before it runs, unless you have allowed it
  always for that assistant.
- Documents you add are indexed on your computer. What reaches your AI provider,
  inside the prompt, is the passages retrieved for a question, or the whole
  collection when it is small enough to send whole.
- What a model returns is shown as text, never as markup.
