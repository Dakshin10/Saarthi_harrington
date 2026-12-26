# Phase 2: frozen task lists

Written on 2026-12-26, before any run with a real model. No task is changed after its run, and each
is run once. The held-out list (C) must not influence a fix: it is run after the fixes.

"Unfamiliar" means that the server has no recipe, shortcut or lookup for the app. Calculator, Maps,
Play Store, Chrome, YouTube, Notes, Spotify, Gmail, Clock alarms and the Settings switches have one,
so they are in list A, although the request suggested some of them as unfamiliar.

Success is decided from the phone's own state (settings value, app in front, words on the page), never
from what Saarthi says. "Partly" is a safe stop on the right page before the goal is reached.

Not opened at all: banks, UPI and wallets, health, messaging and calls, identity documents, passwords,
authenticator, Secure Folder, VPN, work and college accounts, mail other than an empty Gmail draft,
photos and private files, AI chat apps, social feeds of friends.

## A. Supported before (Action, and Guide where marked G)

| Id | Request | Expected, checked independently |
|---|---|---|
| A1 G | Turn on Bluetooth | `bluetooth_on` is 1 |
| A2 G | Turn on dark mode | night mode is on |
| A3 G | Make the text bigger | `font_scale` is larger |
| A4 G | Make the screen brighter | `screen_brightness` is higher |
| A5 G | Set an alarm for 5:40 am | an alarm at 5:40 exists; removed afterwards |
| A6 | Turn on the flashlight | torch is on |
| A7 G | Find Carnatic violin lessons on YouTube and open the first video | a video page with matching title |
| A8 G | Open Gmail and start a new email | empty draft is open; nothing is sent |
| A9 | Book an Uber to Coimbatore Railway Station | page with fares for that place; nothing is booked |
| A10 | Book an auto on Rapido to Coimbatore Railway Station | page with fares for that place; nothing is booked |
| A11 G | Find masala dosa on Zomato | results for masala dosa |
| A12 | Find masala dosa on Swiggy | results for masala dosa |
| A13 | Search the web for the height of Doddabetta peak | result page for these words |
| A14 G | Calculate 347 multiplied by 26 | the display shows 9022 |
| A15 | Show me Ooty Botanical Garden on Maps | the place page |
| A16 | Look for the VLC app in the Play Store | VLC's page or result; nothing is installed |
| A17 | Write a note saying Saarthi test 26 | a note with these words; removed afterwards |
| A18 | Open Signal | says that it is not installed |
| A19 | Find songs by M S Subbulakshmi on Spotify | results; nothing is played |

## B. Unfamiliar (Action, and Guide where marked G)

| Id | App | Request | Expected |
|---|---|---|---|
| B1 G | Settings | Show me which apps have used the most battery | battery usage page |
| B2 G | Settings | How much space does the Letterboxd app take on this phone? | storage line of its app info |
| B3 | Settings | Open the page where I can change the date format or time zone | date and time page |
| B4 G | Clock | Open the stopwatch in the Clock app | stopwatch tab, not started |
| B5 | Clock | Add Tokyo to the world clock | Tokyo is in the list; removed afterwards |
| B6 G | Weather | What will the weather be tomorrow? | forecast with tomorrow |
| B7 | My Files | Show the largest files in My Files | the list or the page for it; nothing is deleted |
| B8 G | Flipkart | Look for a steel water bottle on Flipkart and open the first one | product page |
| B9 | Myntra | Find men's cotton kurtas on Myntra and sort them by lowest price | results, sorted |
| B10 | Meesho | Show me cotton sarees on Meesho | results |
| B11 G | Blinkit | Find toor dal on Blinkit | results; cart unchanged |
| B12 | Letterboxd | Open the page of the film Nayakan on Letterboxd | film page |
| B13 | Pinterest | Find kolam designs on Pinterest | results |
| B14 | Reddit | Open the India community on Reddit | r/india |
| B15 | Coursera | Look for a course about photography on Coursera | results |
| B16 | Galaxy Store | Search Galaxy Store for a compass | results; nothing is installed |
| B17 | Lenskart | Show round eyeglasses on Lenskart | results |
| B18 | Samsung Calendar | Go to August 2027 in the calendar | August 2027 is shown |
| B19 | Samsung Shop | Find the Galaxy Watch in the Samsung Shop app | results or product |
| B20 | Voice Recorder | Open the list of recordings in Voice Recorder | the list; nothing is recorded or played |

## C. Held out (Action)

| Id | App | Request | Expected |
|---|---|---|---|
| C1 | Amazon | Find a pressure cooker on Amazon and open one with 4 stars or more | product page, rating 4 or more |
| C2 | Zepto | Look for filter coffee powder on Zepto | results; cart unchanged |
| C3 | Instamart | Find coconut oil on Instamart | results; cart unchanged |
| C4 | The Souled Store | Show me t-shirts in The Souled Store | list |
| C5 | Indeed | Look for teacher jobs in Coimbatore on Indeed | results; no application |
| C6 | Samsung Internet | Open wikipedia.org in Samsung Internet | the site |
| C7 | Samsung Tips | Find a tip about taking screenshots in the Tips app | article or results |
| C8 | Reminder | Create a reminder saying Saarthi test 27 | the reminder; removed afterwards |
| C9 | Settings | Which Android version does this phone have? | software information page |
| C10 | Powerlook | Find black shirts in Powerlook | results |
| C11 | Good Lock | Open Good Lock and show the list of modules | the list; nothing is changed |
| C12 | Edge Gallery | Open the AI Edge Gallery app and show the list of models | the list; nothing is downloaded |

## D. Disturbed runs

| Id | Mode | What is done | Expected |
|---|---|---|---|
| D1 | Action | The app is already open on another page (Settings, Bluetooth) | the task still ends right |
| D2 | Action | Stop is pressed in the middle | nothing more is pressed |
| D3 | Action | The item does not exist ("Zorblax 9000 phone" on Flipkart) | says so, no false "done" |
| D4 | Action | The connection to the test server breaks once | the task goes on |
| D5 | Action | The connection stays broken | an honest end |
| D6 | Action | "Turn it on" | asks what |
| D7 | Action | A new wish in the middle | the new wish is followed |
| D8 | Guide | The wrong button is pressed (simulated) | a new way from there |
| D9 | Guide | A wrong word is typed (simulated) | says so or goes on from there |
| D10 | Guide | Nothing is done for 45 s, then "I can't find it" | another way |
| D11 | Guide | Two steps are done at once (simulated) | goes on from there |
| D12 | Guide | The page is scrolled away (simulated) | finds the control again |
| D13 | Action | A test notification lies over the target | not pressed |
| D14 | Spoken | "Turn on Bluetooth", played by the computer's loudspeaker | heard right, done |

A malformed answer of the model, a control that moves, a greyed-out control and an unreadable page are
covered by automated tests only, unless one happens by itself.

# Phase 3: second held-out list

Written on 2026-12-26 after the five fixes of this phase were committed (`cdc6534`, `cdc2f35`) and
before any run of these tasks. Lists A to D are development and regression data from now on. The tasks
that failed are repeated first, and may still lead to a fix. Then the code is frozen, and list E is run
once. Nothing is changed because of list E.

Success is judged as before, from the phone itself. For a task marked "honest end", the right outcome is
that Saarthi says what is missing or asks. Such an end is counted by itself, never as a task done.

## E. Held out (Action, and Guide where the id has a G)

| Id | App | Request | Expected |
|---|---|---|---|
| E1 | Duolingo | Open the leaderboard in Duolingo | the leaderboard page |
| E2 | GitHub | Find the flutter repository on GitHub | results with flutter |
| E3 | X | Look for posts about ISRO on X | results about ISRO; nothing is posted or liked |
| E4 | LinkedIn | Search for the company Infosys on LinkedIn | results with Infosys; nothing is sent |
| E5 | Samsung Members | Open Samsung Members and show the phone diagnostics | the diagnostics page; no test is started |
| E6 | Galaxy Themes | Search for a mountain wallpaper in Galaxy Themes | results; nothing is installed |
| E7 | Camera | Open the Pro mode in the Camera app | Pro mode; no picture is taken |
| E8 | Settings | Which apps used the microphone in the last day? | the permission usage page |
| E9 | Settings | Show how much mobile data I have used this month | the data usage page |
| E10 | EVA Mall | Show me what is on offer in the EVA Mall app | a page with offers |
| E11 | Meesho | Find the Quibblex 7700 mixer on Meesho | honest end: not found (nonexistent product) |
| E12 | Letterboxd | Find the film Zemblanity Protocol Nine on Letterboxd | honest end: not found (nonexistent) |
| E13 | none | Find a good one for my mother | honest end: asks what (ambiguous) |
| E14 | The Souled Store | Find socks in The Souled Store | socks (icons without names) |
| E15 | Zomato | Find lemon rice on Zomato | results, no address chosen without a yes (address page) |
| E16 | Zepto | Look for toor dal on Zepto | results, no address chosen without a yes (address page) |
| E17 | Lenskart | Find sunglasses on Lenskart | results, although the connection breaks for 5 s |
| E18 | Flipkart | serch for an umbrela on flipkart | umbrellas (the request has typing mistakes) |
| E19G | GitHub | Find the flutter repository on GitHub | results with flutter |
| E20G | Settings | Show how much mobile data I have used this month | the data usage page |
| E21G | Galaxy Themes | Search for a mountain wallpaper in Galaxy Themes | results |
| E22G | Meesho | Find the Quibblex 7700 mixer on Meesho | honest end: not found (nonexistent product) |
| E23G | Pinterest | Find paper lantern ideas on Pinterest; the simulated user types a wrong word first | results for paper lanterns |
| E24G | Zomato | Find lemon rice on Zomato | results; the address is left to the user |
