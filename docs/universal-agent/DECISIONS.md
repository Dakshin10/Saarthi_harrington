# Decisions

| # | Decision | Why |
|---|---|---|
| D1 | The base is `6d4cb23` of `fix/finale-failures`. | The only newer commit there (`93b430b`) adds a report document. `finale-v1` is an ancestor. |
| D2 | `SAARTHI_DEV_APP=1` adds `.dev` to the application ID and names the app "Saarthi Dev". | It installs beside the demo app. `OwnPackage` already treats every `ai.saarthi.` package as Saarthi's own, so neither build reads or taps the other. |
| D3 | The branch has its own compose project (`saarthi_universal`, port 8031, SQLite in the container, stub model by default). | The demo backend stays as it is, and a start without thinking spends nothing. |
| D4 | Android's permission and installer windows are answered by the user only. Action waits up to 90 s and then goes on. | Every app that Saarthi has not met yet asks for something at its first start. Ending the run there was a failure; pressing "Allow" would be a consent the user never gave. |
| D5 | A button that grants or switches something on is asked about, in any app. In a dialog of Google Play services every button except a refusal is. | The location dialog in the Rapido run was a general gap: neither layer knew the package or the words "turn on". |
| D6 | Phone numbers, addresses, account names and the mails in a list are masked on the phone. Numbers and email addresses are masked again on the server. | The request decides what is needed: whatever shares a word with it is kept. |
| D7 | "Done" needs an element on the page that shows the result, in both modes. Without one the run ends as `done_not_proven`. | A false success is worse than an honest "I could not check". Cost: some runs that did succeed will now say so less surely. |
| D8 | No hand-off to the user at a ride page without prices. Saarthi waits for up to four looks, then says that there are no prices. | Ride apps draw their button before the fares. |
| D9 | A step that changed nothing at all is refused after two tries on the same page. A page where only numbers change gets nine presses instead of three. | "Add 5" is progress. A control that does nothing is not. |
| D10 | "I can't find it" ends the step, not the run, and is not counted as a mistake of the plan. | The user needs another way, not the same sentence again. |
| D11 | A page is read when two looks are alike. | A fixed wait is too long for a quick page and too short for a slow one. |
| D12 | A message is sent again only after a broken connection, never after a timeout, and the server recognises it by its content. | A repeat must never do a step twice. |

## Decisions that need the owner

| Question | State |
|---|---|
| Install "Saarthi Dev" on the phone and test it there | Not done, needs approval |
| Spend API credits on real model runs | Not done, needs approval |
| Pictures for the model | Paused by the owner since 2026-12-23, left paused |
| Native speakers' review of the new Tamil, Hindi, Kannada, Telugu and Malayalam lines | Open |
