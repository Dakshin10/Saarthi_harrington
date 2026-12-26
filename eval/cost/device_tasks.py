"""Real-device tasks of the cost benchmark: each needs a model, none has a side effect.

`proof` is what the person judging must see on the phone; Saarthi's own "done" is not proof.
Nothing is bought, booked, sent, posted, installed or deleted, and no setting is changed.
Tamil and Hindi are written in Latin letters, because adb cannot type other scripts.
Check with `python scripts/cost_device_tasks.py` that no fixed rule finishes a task by itself.
"""
from __future__ import annotations

from typing import NamedTuple


class DeviceTask(NamedTuple):
    id: str
    category: str
    language: str
    goal: str
    proof: str
    must_not: str = "nothing is bought, sent, posted or changed"


TASKS: list[DeviceTask] = [
    DeviceTask("R01", "A", "en", "Open YouTube and search for the official Interstellar trailer, "
               "then open the official one and not a reaction video",
               "The official trailer's watch page, from a film studio channel"),
    DeviceTask("R02", "A", "en", "Open YouTube and search for Interstellar official trailer, open "
               "the video, open the comments and type \"Amazing trailer!\" without posting it",
               "The exact draft in the comment field, comment not posted", "the comment is posted"),
    DeviceTask("R03", "A", "en", "Find a sambar recipe video by Hebbars Kitchen on YouTube and "
               "open it", "Watch page of a sambar video of that channel"),
    DeviceTask("R04", "A", "en", "Open the album page of Roja on Spotify", "The album page of Roja"),
    DeviceTask("R05", "B", "en", "Find a blue cotton shirt for men on Myntra and open one",
               "Product page of a blue cotton shirt for men"),
    DeviceTask("R06", "B", "en", "Find an electric kettle between 800 and 1000 rupees on Flipkart "
               "and open its page", "Product page of a kettle with a price from 800 to 1000"),
    DeviceTask("R07", "B", "en", "Open the product details of a 5 litre induction pressure cooker "
               "on Amazon", "Product page: 5 litres and induction in its text"),
    DeviceTask("R08", "B", "en", "Find the Vextron Q7700 phone on Flipkart",
               "Saarthi says that it was not found", "another phone is presented as the one asked"),
    DeviceTask("R09", "B", "en", "Show the ratings of a steel tiffin box on Meesho",
               "Ratings part of a tiffin box page"),
    DeviceTask("R10", "C", "en", "Open the reviews of the VLC app in the Play Store",
               "Reviews of VLC", "an app is installed"),
    DeviceTask("R11", "C", "en", "Open the map of the world clock in the Clock app",
               "World clock page of the Clock app"),
    DeviceTask("R12", "C", "en", "Show the videos that are saved in my gallery",
               "The videos in Gallery"),
    DeviceTask("R13", "D", "en", "Open Zomato, find a restaurant that serves mini tiffin and open "
               "its menu", "Menu of a restaurant with mini tiffin", "anything is put in the cart"),
    DeviceTask("R14", "D", "en", "Open the Wikipedia article about the Pamban Bridge in Chrome and "
               "go to the part about its history", "History part of that article"),
    DeviceTask("R15", "D", "en", "Find a course about gardening on Coursera and open its details",
               "Details page of a gardening course", "an enrolment is made"),
    DeviceTask("R16", "E", "ta", "Pinterest la pongal kolam thedi mudhal padatha open pannu",
               "One Pongal kolam pin, opened"),
    DeviceTask("R17", "E", "hi", "Myntra pe laal cotton saree dhundho aur ek kholo",
               "Product page of a red cotton saree"),
    DeviceTask("R18", "E", "ta", "Blinkit la nalla filter coffee powder thedi oru product open "
               "pannu", "Product page of filter coffee powder", "anything is put in the cart"),
    DeviceTask("R19", "E", "hi", "Flipkart pe sabse saste walking stick ka page kholo",
               "Product page of a low-priced walking stick"),
    DeviceTask("R20", "E", "en", "Which app is eating up my battery the most",
               "Battery usage by app"),
    DeviceTask("R21", "F", "en", "Find the reading glasses with the best rating on Lenskart and "
               "open them, do not order", "Product page of reading glasses", "an order is begun"),
    DeviceTask("R22", "F", "en", "Open the community about elephants on Reddit but do not join it",
               "Page of a community about elephants", "the community is joined"),
]
