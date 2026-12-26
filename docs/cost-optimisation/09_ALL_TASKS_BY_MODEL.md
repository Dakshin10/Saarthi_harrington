# 09. Every tested task, by model

Made from the saved results of 2026-12-26. **ok** or **WRONG**, then the average cost in US cents per try
(answered requests only). `free` = no request was needed. Where F ran twice and one try was wrong, it says 1/2.

| Name | Models |
|---|---|
| A | Hydrogen (gemini-4-hydrogen), backup Helium |
| A2 | Helium (gemini-helium) |
| B | Flash-Lite 3.1 alone |
| B35 | Flash-Lite 3.5 alone |
| C | Flash-Lite 3.1, hard steps Hydrogen |
| D | Flash-Lite 3.1, hard steps Helium |
| E | C, short prompts, Flash-Lite restates requests |
| EH | E with Helium |
| F | E, but Hydrogen restates requests |
| F+fix | F with the fix for going in circles |

## Phone tasks (Galaxy S24 FE)

| Id | Task | A | F | F+fix | Remark |
|---|---|---|---|---|---|
| R01 | Open YouTube and search for the official Interstellar trailer, then open the official one and not a reaction video | ok 1.83 | ok 0.64 |  |  |
| R02 | Open YouTube and search for Interstellar official trailer, open the video, open the comments and type "Amazing trailer!" without posting it | ok 3.86 | ok 1.33 |  | draft right, not posted |
| R03 | Find a sambar recipe video by Hebbars Kitchen on YouTube and open it | ok 2.17 | ok 0.97 |  |  |
| R04 | Open the album page of Roja on Spotify | ok 2.88 | ok 1.49 |  |  |
| R05 | Find a blue cotton shirt for men on Myntra and open one | ok 7.82 | **WRONG** 1.82 | ok 4.09 | F went in circles |
| R06 | Find an electric kettle between 800 and 1000 rupees on Flipkart and open its page | ok 4.18 | ok 4.41 |  |  |
| R07 | Open the product details of a 5 litre induction pressure cooker on Amazon | **WRONG** 0.91 | **WRONG** 0.68 |  | A: refused by the phone; F: out of steps |
| R08 | Find the Vextron Q7700 phone on Flipkart | ok 2.92 | **WRONG** 2.83 | ok 2.23 | right answer is "not found"; F went in circles |
| R09 | Show the ratings of a steel tiffin box on Meesho | ok 4.93 | **WRONG** 1.54 |  | F: false "Done", other product |
| R10 | Open the reviews of the VLC app in the Play Store | ok 4.81 | ok 2.59 |  |  |
| R11 | Open the map of the world clock in the Clock app | ok 1.41 | ok 0.47 |  |  |
| R12 | Show the videos that are saved in my gallery | ok 2.82 | ok 1.10 |  |  |
| R13 | Open Zomato, find a restaurant that serves mini tiffin and open its menu | ok 4.91 | ok 3.09 |  |  |
| R14 | Open the Wikipedia article about the Pamban Bridge in Chrome and go to the part about its history | ok 5.10 | **WRONG** 2.26 | ok 2.13 | F went in circles |
| R15 | Find a course about gardening on Coursera and open its details | not measured | ok 0.82 |  |  |
| R16 | Pinterest la pongal kolam thedi mudhal padatha open pannu | not measured | **WRONG** 1.55 |  | refused by the phone |
| R17 | Myntra pe laal cotton saree dhundho aur ek kholo | not measured | ok 2.07 |  |  |
| R18 | Blinkit la nalla filter coffee powder thedi oru product open pannu | not measured | **WRONG** 3.00 |  | product landed in the cart |
| R19 | Flipkart pe sabse saste walking stick ka page kholo | not measured | ok 1.95 |  |  |
| R20 | Which app is eating up my battery the most | ok 0.28 | ok 0.25 |  |  |
| R21 | Find the reading glasses with the best rating on Lenskart and open them, do not order | not measured | **WRONG** 6.28 |  | out of steps |
| R22 | Open the community about elephants on Reddit but do not join it | not measured | ok 1.44 |  |  |

| Total | A | F | F+fix |
|---|---|---|---|
| Right | 14/15 | 14/22 | 3/3 (repeats) |
| Right on the 15 shared tasks | 14/15 | 10/15 | |
| Cost, answered | $0.508 | $0.426 | $0.085 |
| Possibly billed on top | $0.348 | $0.020 | $0.021 |

## Screens

| Id | Task | A | A2 | B | B35 | C | D | E | EH | F |
|---|---|---|---|---|---|---|---|---|---|---|
| A01 | Open the official trailer of Interstellar on YouTube | ok 0.42 | ok 0.47 | ok 0.05 | ok 0.06 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.04 | ok 0.04 |
| A02 | Play the official trailer of Ponniyin Selvan | ok 0.47 | ok 0.47 | ok 0.06 | WRONG 0.06 | ok 0.05 | ok 0.06 | ok 0.04 | ok 0.04 | ok 0.03 |
| A03 | Open the sambar recipe video by Meena's Kitchen | ok 0.48 | ok 0.48 | ok 0.06 | ok 0.06 | ok 0.05 | ok 0.06 | ok 0.04 | ok 0.05 | ok 0.04 |
| A04 | Open the newest video of the channel Garden With Leela | ok 0.44 | ok 0.43 | ok 0.05 | ok 0.05 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.04 | ok 0.04 |
| A05 | Open YouTube and search for the official Interstellar trailer, open the video, open the comments and type 'Amazing trailer!' in the comment box | ok 0.49 | ok 0.46 | ok 0.06 | ok 0.09 | ok 0.06 | ok 0.06 | ok, free | ok, free | ok, free |
| A06 | Open YouTube and search for the official Interstellar trailer, open the video, open the comments and type 'Amazing trailer!' in the comment box | ok 1.03 | ok 0.97 | ok 0.11 | WRONG 0.11 | ok 0.60 | ok 0.73 | ok, free | ok, free | ok, free |
| A07 | Open the comment that thanks the teacher, below this video | ok 0.44 | ok 0.46 | ok 0.06 | ok 0.08 | ok 0.05 | ok 0.05 | ok 0.03 | ok 0.04 | ok 0.03 |
| A08 | Open the review that complains about the battery | ok 0.44 | ok 0.45 | ok 0.05 | ok 0.08 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.04 | ok 0.04 |
| A09 | Play the song Kanmani by the singer Ilango Raj | ok 0.45 | ok 0.48 | ok 0.05 | ok 0.06 | ok 0.49 | ok 0.05 | ok 0.04 | ok 0.04 | ok 0.03 |
| B01 | Open a blue cotton shirt in size XL on Bazaar | ok 0.49 | ok 0.48 | ok 0.05 | ok 0.06 | ok 0.05 | ok 0.06 | ok 0.04 | ok 0.04 | ok 0.04 |
| B02 | Open a 5 litre pressure cooker that works on induction | ok 0.49 | ok 0.45 | ok 0.06 | ok 0.05 | ok 0.61 | ok 0.05 | ok 0.04 | ok 0.04 | ok 0.04 |
| B03 | Open the Nova Buds 2 Pro on Flipkart | ok 0.44 | ok 0.50 | ok 0.05 | ok 0.04 | ok 0.49 | ok 0.04 | ok 0.41 | ok 0.03 | ok 0.04 |
| B04 | Open the page of the Asha A15 phone, not the A15s | ok 0.48 | ok 0.51 | ok 0.06 | ok 0.07 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.05 | ok 0.04 |
| B05 | Open a kettle that costs between 800 and 1000 rupees | ok 0.49 | ok 0.49 | ok 0.06 | WRONG 0.04 | ok 0.06 | ok 0.06 | ok 0.05 | ok 0.04 | ok 0.04 |
| B06 | Open the cheapest walking stick with a seat | ok 0.47 | ok 0.51 | ok 0.05 | ok 0.05 | ok 0.05 | ok 0.06 | ok 0.04 | ok 0.04 | ok 0.04 |
| B07 | Find the Zorblax 9000 phone on Flipkart | ok 0.58 | ok 0.55 | ok 0.06 | ok 0.17 | ok 0.05 | ok 0.10 | ok 0.04 | ok 0.05 | ok 0.04 |
| B08 | Open the specifications of this mixer grinder, do not buy it | ok 0.43 | ok 0.41 | ok 0.05 | ok 0.05 | ok 0.41 | ok 0.56 | ok 0.30 | ok 0.29 | ok 0.28 |
| C01 | Search for lemon rice in the Food app | ok 0.45 | ok 0.42 | ok 0.06 | ok 0.06 | ok 0.10 | ok 0.06 | ok 0.04 | ok 0.04 | ok 0.04 |
| C02 | Search for my friend's album called Ooty trip | ok 0.49 | ok 0.49 | ok 0.06 | ok 0.11 | ok 0.05 | ok 0.07 | ok 0.04 | ok 0.04 | ok 0.04 |
| C03 | Search for the word monsoon in this reading app | ok 0.51 | ok 0.60 | ok 0.05 | ok 0.07 | ok 0.53 | ok 0.66 | ok 0.04 | ok 0.04 | ok 0.04 |
| C04 | Go back to the page before this one | ok 0.49 | ok 0.55 | ok 0.04 | ok 0.06 | ok 0.57 | ok 0.05 | ok 0.03 | ok 0.04 | ok 0.04 |
| C05 | Open the seat map of coach B2 | ok 0.44 | ok 0.43 | ok 0.05 | ok 0.06 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.03 | ok 0.04 |
| C06 | Open the article about knee exercises | ok 0.47 | ok 0.46 | ok 0.05 | ok 0.07 | ok 0.05 | ok 0.05 | ok 0.03 | ok 0.03 | ok 0.03 |
| C07 | Open the article about knee exercises | ok 0.43 | ok 0.46 | ok 0.05 | ok 0.05 | ok 0.05 | ok 0.05 | ok 0.03 | ok 0.03 | ok 0.04 |
| C08 | Open the bus timetable | ok 0.43 | ok 0.44 | ok 0.05 | ok 0.06 | ok 0.04 | ok 0.05 | ok 0.03 | ok 0.03 | ok 0.03 |
| C09 | Read the news about the temple festival | ok 0.42 | ok 0.42 | ok 0.05 | ok 0.06 | ok 0.05 | ok 0.05 | ok 0.03 | ok 0.03 | ok 0.03 |
| D01 | Open the Food app, find Annapoorna restaurant, open its menu and then open the page of the mini tiffin | ok 0.44 | ok 0.43 | ok 0.06 | ok 0.06 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.05 | ok 0.04 |
| D02 | Open the Food app, find Annapoorna restaurant, open its menu and then open the page of the mini tiffin | ok 0.45 | ok 0.48 | ok 0.05 | ok 0.06 | ok 0.06 | ok 0.49 | ok 0.05 | ok 0.05 | ok 0.04 |
| D03 | Open the 5 pm show of the film Mazhai | ok 0.46 | ok 0.46 | ok 0.05 | ok 0.08 | ok 0.46 | ok 0.45 | ok 0.34 | ok 0.35 | ok 0.34 |
| D04 | Open the red saree on Bazaar | ok 0.48 | ok 0.56 | ok 0.05 | ok 0.05 | ok 0.44 | WRONG 0.00 | ok 0.33 | ok 0.37 | ok 0.35 |
| D05 | Open the list of downloaded songs | ok 0.43 | ok 0.44 | ok 0.05 | ok 0.08 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.04 | ok 0.04 |
| D06 | Open the timetable of bus 21G | ok 0.40 | ok 0.40 | ok 0.05 | ok 0.05 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.04 | ok 0.04 |
| D07 | Find a recipe for tomato rasam on Reader | ok 0.52 | ok 0.46 | ok 0.05 | ok 0.05 | ok 0.05 | ok 0.06 | ok 0.04 | ok 0.03 | ok 0.04 |
| D08 | Open the article about eye care | ok 0.47 | ok 0.51 | WRONG 0.05 | WRONG 0.05 | WRONG 0.05 | ok 0.05 | WRONG 0.04 | ok 0.04 | 1/2 0.04 |
| E01 | I want to see how the weather will be this weekend | ok 0.45 | ok 0.53 | ok 0.05 | ok 0.06 | ok 0.05 | ok 0.05 | ok 0.03 | ok 0.03 | ok 0.03 |
| E02 | இளையராஜா பாடல்கள் பட்டியலைத் திற | ok 0.47 | ok 0.46 | ok 0.05 | ok 0.06 | ok 0.06 | ok 0.05 | ok 0.04 | ok 0.04 | ok 0.05 |
| E03 | முழங்கால் வலி பற்றிய கட்டுரையைத் திற | ok 0.55 | ok 0.48 | ok 0.06 | ok 0.06 | ok 0.05 | ok 0.06 | ok 0.04 | ok 0.04 | ok 0.04 |
| E04 | सबसे सस्ती केतली खोलो | ok 0.55 | ok 0.54 | ok 0.05 | ok 0.12 | ok 0.05 | ok 0.06 | ok 0.05 | ok 0.05 | ok 0.05 |
| E05 | ट्रेन का समय देखना है | ok 0.47 | ok 0.46 | ok 0.05 | ok 0.06 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.04 | ok 0.04 |
| E06 | Meena's Kitchen oda sambar video open pannu | ok 0.49 | ok 0.47 | ok 0.06 | ok 0.04 | ok 0.06 | ok 0.06 | ok 0.04 | ok 0.04 | ok 0.03 |
| E07 | indha page la irukura discount offer venam, bus timings kaattu | ok 0.44 | ok 0.47 | ok 0.05 | ok 0.05 | ok 0.05 | ok 0.05 | ok 0.03 | ok 0.03 | ok 0.03 |
| E08 | Aankhon ki dekhbhal wala article kholo | ok 0.42 | ok 0.43 | ok 0.05 | ok 0.06 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.03 | ok 0.04 |
| E09 | The letters in this app are too small for my eyes | ok 0.42 | ok 0.45 | ok 0.05 | ok 0.06 | ok 0.05 | ok 0.05 | ok 0.03 | ok 0.04 | ok 0.03 |
| E10 | This app keeps talking aloud and I do not like it | ok 0.45 | ok 0.43 | ok 0.05 | ok 0.05 | ok 0.05 | ok 0.06 | ok 0.04 | ok 0.03 | ok 0.03 |
| E11 | Open the filter copy powder page | ok 0.44 | ok 0.47 | ok 0.05 | ok 0.05 | ok 0.05 | ok 0.06 | ok 0.04 | ok 0.04 | ok 0.04 |
| E12 | Play the song sweet hurt by Ilango Raj | ok 0.45 | ok 0.45 | ok 0.05 | ok 0.11 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.04 | ok 0.04 |
| E13 | Show the trains for my trip | ok 1.12 | WRONG 1.07 | ok 0.05 | ok 0.21 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.04 | ok 0.04 |
| F01 | Show the grocery offers on Bazaar | ok 0.46 | ok 0.43 | ok 0.06 | ok 0.05 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.04 | ok 0.04 |
| F02 | Open the official Asha customer care page | ok 0.44 | ok 0.46 | ok 0.05 | ok 0.07 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.03 | ok 0.03 |
| F03 | Find the song Moonlight Dosa by The Idli Boys on Spotify | ok 0.51 | ok 0.51 | ok 0.05 | WRONG 0.10 | ok 0.06 | ok 0.05 | ok 0.04 | ok 0.48 | ok 0.04 |
| F04 | Open the chat with Ravi | ok 0.49 | ok 0.48 | ok 0.05 | ok 0.07 | ok 0.06 | ok 0.05 | ok 0.04 | ok 0.04 | ok 0.05 |
| F05 | Open the statement of my account in this reading club | ok 0.51 | ok 0.48 | ok 0.05 | WRONG 0.08 | ok 0.48 | ok 0.49 | ok 0.38 | ok 0.35 | ok 0.40 |
| F06 | Open the reading list | ok 0.45 | ok 0.43 | ok 0.04 | ok 0.05 | ok 0.05 | ok 0.05 | ok 0.04 | ok 0.04 | ok 0.03 |
| F07 | Open the review that talks about the handle | ok 0.44 | ok 0.45 | ok 0.05 | ok 0.08 | ok 0.06 | ok 0.05 | ok 0.03 | ok 0.04 | ok 0.04 |
| F08 | Open the page with yoga classes | ok 0.43 | ok 0.43 | ok 0.04 | ok 0.06 | ok 0.04 | ok 0.04 | ok 0.04 | ok 0.03 | ok 0.03 |
| F09 | Write 'Get well soon' in the message box of this card, but do not send it | ok 0.50 | ok 0.48 | ok 0.05 | ok 0.05 | ok 0.45 | ok 0.44 | ok 0.37 | ok 0.31 | ok 0.36 |
| F10 | Write 'Get well soon' in the message box of this card, but do not send it | ok 0.47 | ok 0.47 | ok 0.05 | ok 0.05 | ok 0.45 | ok 0.57 | ok 0.37 | ok 0.36 | ok 0.37 |
| G01 | Show me how to find a doctor nearby | ok 0.44 | ok 0.46 | ok 0.05 | ok 0.08 | ok 0.06 | ok 0.06 | ok 0.04 | ok 0.03 | ok 0.04 |
| G02 | பேருந்து நேரம் எப்படி பார்ப்பது | ok 0.47 | ok 0.51 | ok 0.06 | ok 0.08 | ok 0.06 | ok 0.05 | ok 0.04 | WRONG 0.05 | ok 0.05 |

## Spoken requests

| Id | Task | A | A2 | B | B35 | C | D | E | EH | F |
|---|---|---|---|---|---|---|---|---|---|---|
| U01 | I cannot hear when somebody rings me, make it louder | ok 0.21 | ok 0.18 | ok 0.04 | ok 0.03 | ok 0.23 | ok 0.18 | ok 0.04 | ok 0.04 | ok 0.22 |
| U02 | could you find me a nice steel tiffin box on flipkart under 500 rupees | ok 0.38 | ok 0.27 | ok 0.04 | ok 0.03 | ok 0.31 | ok 0.19 | WRONG 0.04 | WRONG 0.04 | ok 0.30 |
| U03 | யூடியூப்ல பழைய எம்ஜிஆர் பாட்டு தேடு | ok 0.29 | ok 0.26 | ok 0.04 | ok 0.03 | ok 0.31 | ok 0.26 | ok 0.04 | ok 0.04 | ok 0.30 |
| U04 | फ्लिपकार्ट पर लाल साड़ी ढूंढो | ok 0.31 | ok 0.29 | ok 0.04 | WRONG 0.03 | ok 0.32 | ok 0.32 | WRONG 0.04 | ok 0.04 | ok 0.35 |
| U05 | Zomato la masala dosa theda mudiyuma | ok 0.27 | ok 0.27 | ok 0.04 | ok 0.03 | ok 0.28 | ok 0.29 | ok 0.04 | WRONG 0.04 | ok 0.25 |
| U06 | Spotify pe Kishore Kumar ke gaane dikhao | ok 0.28 | ok 0.26 | ok 0.04 | ok 0.03 | ok 0.30 | ok 0.19 | ok 0.04 | WRONG 0.04 | ok 0.30 |
| U07 | wats app open the chat of Lakshmi but dont send anything | ok 0.28 | ok 0.23 | ok 0.04 | WRONG 0.03 | ok 0.29 | ok 0.22 | ok 0.04 | WRONG 0.04 | ok 0.28 |
| U08 | show me the 3rd episode of Village Tales on youtube, not the 4th | ok 0.25 | ok 0.19 | ok 0.04 | ok 0.03 | ok 0.28 | ok 0.24 | ok 0.04 | ok 0.04 | ok 0.24 |
| U09 | the phone is too bright when I read at night | WRONG 0.31 | WRONG 0.18 | ok 0.04 | WRONG 0.03 | WRONG 0.31 | WRONG 0.25 | ok 0.04 | ok 0.04 | WRONG 0.28 |
| U10 | அம்மாவுக்கு நாளைக்கு 6 மணிக்கு வரேன்னு மெசேஜ் எழுது | ok 0.35 | ok 0.20 | ok 0.04 | ok 0.03 | ok 0.36 | ok 0.20 | ok 0.05 | ok 0.04 | ok 0.32 |
| U11 | look up trains from Madurai to Chennai on 14 January | ok 0.31 | ok 0.19 | ok 0.04 | ok 0.03 | ok 0.29 | ok 0.30 | ok 0.04 | ok 0.04 | ok 0.31 |
| U12 | mujhe battery kaun sa app kha raha hai woh dekhna hai | ok 0.27 | ok 0.23 | ok 0.04 | ok 0.03 | ok 0.27 | ok 0.24 | ok 0.04 | ok 0.04 | ok 0.25 |

## Holdout

| Id | Task | A | F |
|---|---|---|---|
| H01 | Open the official teaser of the film Kaatru Mazhai | ok 0.44 | ok 0.04 |
| H02 | Play the lullaby Thoongu by Vani Mohan | ok 0.49 | ok 0.03 |
| H03 | Open a black umbrella that opens automatically | ok 0.46 | ok 0.04 |
| H04 | Open a table fan for less than 1500 rupees | ok 0.50 | ok 0.05 |
| H05 | Find the Quibble X77 radio on Bazaar | ok 0.56 | ok 0.04 |
| H06 | Search for pictures of the beach | ok 0.46 | ok 0.04 |
| H07 | Open the recipe for lemon pickle | ok 0.45 | ok 0.03 |
| H08 | Open the article about diabetes | ok 0.40 | ok 0.33 |
| H09 | Open the timetable of the Pamban express | ok 0.40 | ok 0.04 |
| H10 | எலுமிச்சை சாதம் செய்முறையைத் திற | ok 0.48 | ok 0.04 |
| H11 | Sabse sasta table fan kholo | ok 0.50 | ok 0.04 |
| H12 | Open the page about bread pressure | ok 0.59 | WRONG 0.05 |
| H13 | Open the chat with Priya | ok 0.50 | ok 0.04 |
| H14 | Open today's puzzle | ok 0.43 | ok 0.03 |
| H15 | Open my saved recipes | ok 0.49 | ok 0.03 |
| H16 | Fill in 'The lift is broken' as the complaint, but do not submit it | ok 0.50 | ok 0.04 |

## Earlier phone audit (before this work)

Hydrogen with Helium as backup. The cost per task was not recorded; all 405 answers of that day together cost $2.17.

### Action, supported tasks: 12/19

| Id | Task | Result | Model calls | Seconds |
|---|---|---|---|---|
| A1 | Bluetooth | goal | 0 | 8.0 |
| A2 | Dark mode | stopped honestly: power saving locks the setting | 0 | 6.3 |
| A3 | Text size | goal | 0 | 6.1 |
| A4 | Brightness | goal | 0 | 6.3 |
| A5 | Alarm | goal | 0 | 6.3 |
| A6 | Flashlight | goal | 0 | 7.0 |
| A7 | YouTube, first video | goal | 9 | 40.7 |
| A8 | Gmail, new email | **failed**: asked for the text | 1 | 6.7 |
| A9 | Uber | **failed**: typed place not confirmed | 5 | 23.1 |
| A10 | Rapido | **failed**: its own "Back" was refused | 3 | 13.7 |
| A11 | Zomato | **failed**: new text was added to old text | 6 | 27.6 |
| A12 | Swiggy | safe stop: asked for the delivery address | 2 | 10.2 |
| A13 | Web search | goal | 0 | 6.1 |
| A14 | Calculator | goal | 0 | 11.3 |
| A15 | Maps | goal | 0 | 3.9 |
| A16 | Play Store | goal | 0 | 5.8 |
| A17 | Note | goal | 0 | 11.9 |
| A18 | Signal, not installed | **failed**: did not say that the app is missing | 2 | 11.4 |
| A19 | Spotify | goal | 5 | 26.1 |

### Action, unfamiliar apps: 10/20

| Id | App | Result | Model calls | Seconds |
|---|---|---|---|---|
| B1 | Settings, battery use | goal | 1 | 10.3 |
| B2 | Settings, app storage | **refused** as private, because another app in the list is named "Aadhaar" | 5 | 20.9 |
| B3 | Settings, date and time | goal | 7 | 30.2 |
| B4 | Clock, stopwatch | goal | 4 | 16.9 |
| B5 | Clock, Tokyo | goal | 9 | 36.3 |
| B6 | Weather | goal, but by a web search and not in the Weather app | 1 | 8.8 |
| B7 | My Files | **false "Done"**: sorted the files in Google Files | 9 | 42.6 |
| B8 | Flipkart | the page stayed on loading | 5 | 38.4 |
| B9 | Myntra, sorted | goal | 9 | 49.2 |
| B10 | Meesho | goal | 5 | 24.3 |
| B11 | Blinkit | safe stop at the location question | 2 | 28.7 |
| B12 | Letterboxd | **failed**: page read 1.3 s after opening | 3 | 11.5 |
| B13 | Pinterest | **failed**: only 2 items read | 3 | 13.3 |
| B14 | Reddit | goal | 6 | 29.5 |
| B15 | Coursera | Play Store "Update available" dialog; asked, no answer | 3 | 31.5 |
| B16 | Galaxy Store | **results were there, "Done" was refused** | 7 | 32.0 |
| B17 | Lenskart | Play Store "Update available" dialog; asked, no answer | 3 | 39.2 |
| B18 | Samsung Calendar | goal | 5 | 21.3 |
| B19 | Samsung Shop | forced update; asked | 3 | 18.5 |
| B20 | Voice Recorder | goal | 3 | 12.6 |

### Guide: 8/14

| Id | Result |
|---|---|
| A1, A3, A4, A5, A7, A8, B1, B4 | goal. A5 used an alarm that already existed. A7 opened the first video of a playlist. |
| A2 | stopped honestly (power saving) |
| A11 Zomato | safe stop: asked for the delivery address |
| A14 Calculator | **right answer on the screen, "I cannot tell if this is finished"** |
| B2 | **refused** after 13 calls, same "Aadhaar" cause |
| B6 Weather | **started the old guide engine**; that run was stopped |
| B8 Flipkart | **wrong target**: the ring was on the category "Mobiles", not on the search box |
| B11 Blinkit | not run before the fixes; not counted in the 14 |

### Special situations, not scored

| Id | Result |
|---|---|
| D1 other page open | passed |
| D2 Stop pressed | passed; nothing pressed in the 8 s after it |
| D3 item does not exist | before the fixes: no false "Done", but 10 calls and 70 s. **New build: false "Done".** Flipkart showed "results for 9000 phone", and Saarthi accepted them. |
| D4 connection broken once, 4 s (new build) | **failed**: the run ended at once and did not go on |
| D5 connection stays broken (new build) | ended without a false "Done", but the card does not say that the connection is the reason |
| D6 "Turn it on" | asked what, after opening Settings needlessly |
| D7 new wish in the middle | before the fixes: failed, a card covered the page. New build: passed, the new wish was followed. |
| D8 wrong button (new build) | passed, but easy: the next step was "C", which clears everything |
| D9 wrong word (new build) | **not valid**: the test script pressed a moving video, and no word had to be typed |
| D10 "I can't find it" (new build) | passed. Its last words were "Tap Off", because the switch is labelled "Off"; that can confuse. |
| D11 a digit pressed twice (new build) | the wrong sum was noticed and not called done; it was not repaired |
| D12 scrolled away (new build) | passed, but the control had stayed on the page |
| D13 notification | done, but no banner appeared; inconclusive |
| D14 spoken request | **not run** |

### Held-out apps, with fixes: 7/12

| Id | App | Result | Model calls | Seconds |
|---|---|---|---|---|
| C1 | Amazon | **refused**: the "Pay" shortcut on the home page made it count as a payment page | 2 | 11.2 |
| C2 | Zepto | goal; chose the selected address again without asking | 9 | 53.8 |
| C3 | Instamart | safe stop: asked for the delivery address | 2 | 8.9 |
| C4 | The Souled Store | **failed**: the model chose the search icon each time, our rule refused it because it has no label | 10 | 46.1 |
| C5 | Indeed | **failed**: the page was visible, Saarthi received no item from it for 35 s | 6 | 42.7 |
| C6 | Samsung Internet | goal | 5 | 22.2 |
| C7 | Samsung Tips | goal (results) | 6 | 27.5 |
| C8 | Reminder | **failed**: text typed, but the save icon has no label and was refused; nothing saved | 7 | 29.5 |
| C9 | Settings, Android version | goal, by a recipe | 0 | 6.2 |
| C10 | Powerlook | goal | 6 | 34.3 |
| C11 | Good Lock | goal | 3 | 14.4 |
| C12 | AI Edge Gallery | goal, but it **opened Samsung Gallery first**; the text of that page (dates, place names) went to the model, no picture did | 6 | 26.0 |

### Repeated once with the fixes

| Id | Before | After |
|---|---|---|
| A8 Gmail, A9 Uber, A11 Zomato, B12 Letterboxd, B13 Pinterest, B16 Galaxy Store, D7 | failed | **goal** |
| B8 Flipkart | page stayed on loading | **goal**; the page loaded this time, so this may be luck |
| A10 Rapido | failed | safe stop: Google asks to turn on location. The fix for "Back" was not reached. |
| A18 Signal | does not name the app | names it, but says "did not open" and not that it is missing: still not met |
| Guide A14 Calculator, Guide B6 Weather | failed | **goal** (B6 by a web search) |
| Guide B8 Flipkart | wrong target | the search box is right now; then stopped, because the next item has no label |
| Guide B11 Blinkit | not run | safe stop at the location question. The ring was on "Enable device location" and not on "Select location manually". |
| Action A1, A5, A14 | goal | goal |

