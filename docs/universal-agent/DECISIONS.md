# Decisions

| # | Decision | Why |
|---|---|---|
| D1 | The base is `6d4cb23` of `fix/finale-failures`. | The only newer commit there (`93b430b`) adds a report document. `finale-v1` is an ancestor. |
| D2 | `SAARTHI_DEV_APP=1` adds `.dev` to the application ID and names the app "Saarthi Dev". | It installs beside the demo app. `OwnPackage` already treats every `ai.saarthi.` package as Saarthi's own, so neither build reads or taps the other. |
| D3 | The branch has its own compose project (`saarthi_universal`, port 8031, SQLite in the container, stub model by default). | The demo backend stays as it is, and a start without thinking spends nothing. |
| D4 | Android's permission and installer windows are answered by the user only. Action waits up to 90 s and then goes on. | Every app that Saarthi has not met yet asks for something at its first start. Ending the run there was a failure; pressing "Allow" would be a consent the user never gave. |
| D5 | A button that grants or switches something on is asked about, in any app. In a dialog of Google Play services every button except a refusal is. | The location dialog in the Rapido run was a general gap: neither layer knew the package or the words "turn on". |
| D6 | Phone numbers, addresses, account names and the mails in a list are masked on the phone. Numbers and email addresses are masked again on the server. | The request decides what is needed: whatever shares a word with it is kept. |
