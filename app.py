#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OnlineSMS — SMS verification website (single file Flask app).

Run:
    pip install flask
    python app.py
Then open http://127.0.0.1:5000

Pages:
    /              Home (hero + how it works + free numbers + tariffs + FAQ)
    /numbers       Choose a service / country and get a number
    /prices        Price table for every country
    /free-numbers  Free public numbers with sample messages
    /receive/<id>  Number screen: phone, countdown, incoming SMS
    /api-docs      REST API documentation
    /faq           FAQ
    /reviews       Reviews
    /login /register /profile /logout
"""

import os
import re
import json
import time
import random
import hashlib
import sqlite3

import requests

from flask import (
    Flask, request, redirect, session, url_for, jsonify, g,
    render_template_string, flash, abort,
)
from werkzeug.security import generate_password_hash, check_password_hash

# --------------------------------------------------------------------------- #
#  Config
# --------------------------------------------------------------------------- #

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", "/tmp/onlinesim.db")

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me-in-production-9f3a7c")
app.config["SESSION_COOKIE_NAME"] = "os_session"

# --------------------------------------------------------------------------- #
#  Number provider (live numbers + incoming OTP)
# --------------------------------------------------------------------------- #

# The API key can be set in any of these places (first one wins):
#   1. environment variable  AX_API_KEY
#   2. the site admin page   /admin   (stored in the settings table)
#   3. text file             api_key.txt next to this file
#   4. the default below
AX_BASE_URL = os.environ.get("AX_API_BASE", "https://axnumberserver.shop/number/api").rstrip("/")
AX_UA = (
    "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/158.0.0.0 Mobile Safari/537.36"
)
AX_DEFAULT_KEY = "b6dccf2e5692a13cbc492e1ecc4d495bbca95568"

# --------------------------------------------------------------------------- #
#  Data
# --------------------------------------------------------------------------- #

COUNTRIES = [
    dict(code="US", name="United States", flag="🇺🇸", dial="+1", price=0.35, stock=18240),
    dict(code="GB", name="United Kingdom", flag="🇬🇧", dial="+44", price=0.40, stock=9210),
    dict(code="DE", name="Germany", flag="🇩🇪", dial="+49", price=0.45, stock=8150),
    dict(code="FR", name="France", flag="🇫🇷", dial="+33", price=0.50, stock=6420),
    dict(code="CA", name="Canada", flag="🇨🇦", dial="+1", price=0.30, stock=5310),
    dict(code="NL", name="Netherlands", flag="🇳🇱", dial="+31", price=0.42, stock=4150),
    dict(code="IT", name="Italy", flag="🇮🇹", dial="+39", price=0.48, stock=3900),
    dict(code="ES", name="Spain", flag="🇪🇸", dial="+34", price=0.46, stock=3720),
    dict(code="PL", name="Poland", flag="🇵🇱", dial="+48", price=0.28, stock=6100),
    dict(code="UA", name="Ukraine", flag="🇺🇦", dial="+380", price=0.22, stock=5400),
    dict(code="RU", name="Russia", flag="🇷🇺", dial="+7", price=0.19, stock=12400),
    dict(code="KZ", name="Kazakhstan", flag="🇰🇿", dial="+7", price=0.24, stock=3200),
    dict(code="TR", name="Turkey", flag="🇹🇷", dial="+90", price=0.26, stock=4600),
    dict(code="IN", name="India", flag="🇮🇳", dial="+91", price=0.15, stock=18500),
    dict(code="ID", name="Indonesia", flag="🇮🇩", dial="+62", price=0.17, stock=9800),
    dict(code="PH", name="Philippines", flag="🇵🇭", dial="+63", price=0.18, stock=7400),
    dict(code="VN", name="Vietnam", flag="🇻🇳", dial="+84", price=0.16, stock=6900),
    dict(code="TH", name="Thailand", flag="🇹🇭", dial="+66", price=0.20, stock=4100),
    dict(code="MY", name="Malaysia", flag="🇲🇾", dial="+60", price=0.21, stock=3600),
    dict(code="BR", name="Brazil", flag="🇧🇷", dial="+55", price=0.23, stock=7700),
    dict(code="MX", name="Mexico", flag="🇲🇽", dial="+52", price=0.25, stock=5200),
    dict(code="AR", name="Argentina", flag="🇦🇷", dial="+54", price=0.27, stock=2900),
    dict(code="AU", name="Australia", flag="🇦🇺", dial="+61", price=0.38, stock=3300),
    dict(code="JP", name="Japan", flag="🇯🇵", dial="+81", price=0.44, stock=2800),
    dict(code="KR", name="South Korea", flag="🇰🇷", dial="+82", price=0.42, stock=2400),
    dict(code="CN", name="China", flag="🇨🇳", dial="+86", price=0.36, stock=5800),
    dict(code="HK", name="Hong Kong", flag="🇭🇰", dial="+852", price=0.34, stock=2100),
    dict(code="SG", name="Singapore", flag="🇸🇬", dial="+65", price=0.37, stock=1900),
    dict(code="AE", name="UAE", flag="🇦🇪", dial="+971", price=0.40, stock=2200),
    dict(code="SA", name="Saudi Arabia", flag="🇸🇦", dial="+966", price=0.41, stock=1800),
    dict(code="EG", name="Egypt", flag="🇪🇬", dial="+20", price=0.24, stock=3900),
    dict(code="NG", name="Nigeria", flag="🇳🇬", dial="+234", price=0.22, stock=3100),
    dict(code="ZA", name="South Africa", flag="🇿🇦", dial="+27", price=0.26, stock=2600),
    dict(code="RO", name="Romania", flag="🇷🇴", dial="+40", price=0.29, stock=3500),
    dict(code="CZ", name="Czechia", flag="🇨🇿", dial="+420", price=0.31, stock=2700),
    dict(code="SE", name="Sweden", flag="🇸🇪", dial="+46", price=0.39, stock=2000),
    dict(code="CH", name="Switzerland", flag="🇨🇭", dial="+41", price=0.47, stock=1700),
    dict(code="AT", name="Austria", flag="🇦🇹", dial="+43", price=0.43, stock=1900),
    dict(code="PT", name="Portugal", flag="🇵🇹", dial="+351", price=0.35, stock=2300),
    dict(code="GR", name="Greece", flag="🇬🇷", dial="+30", price=0.33, stock=1600),
    dict(code="BY", name="Belarus", flag="🇧🇾", dial="+375", price=0.20, stock=2800),
    dict(code="BG", name="Bulgaria", flag="🇧🇬", dial="+359", price=0.26, stock=3000),
    dict(code="HR", name="Croatia", flag="🇭🇷", dial="+385", price=0.33, stock=1900),
    dict(code="CY", name="Cyprus", flag="🇨🇾", dial="+357", price=0.36, stock=1200),
    dict(code="DK", name="Denmark", flag="🇩🇰", dial="+45", price=0.41, stock=2100),
    dict(code="EE", name="Estonia", flag="🇪🇪", dial="+372", price=0.32, stock=1500),
    dict(code="FI", name="Finland", flag="🇫🇮", dial="+358", price=0.40, stock=2200),
    dict(code="HU", name="Hungary", flag="🇭🇺", dial="+36", price=0.30, stock=2600),
    dict(code="IE", name="Ireland", flag="🇮🇪", dial="+353", price=0.37, stock=1800),
    dict(code="LV", name="Latvia", flag="🇱🇻", dial="+371", price=0.31, stock=1600),
    dict(code="LT", name="Lithuania", flag="🇱🇹", dial="+370", price=0.31, stock=1700),
    dict(code="MD", name="Moldova", flag="🇲🇩", dial="+373", price=0.24, stock=1400),
    dict(code="NO", name="Norway", flag="🇳🇴", dial="+47", price=0.45, stock=1500),
    dict(code="RS", name="Serbia", flag="🇷🇸", dial="+381", price=0.27, stock=2000),
    dict(code="SK", name="Slovakia", flag="🇸🇰", dial="+421", price=0.30, stock=1900),
    dict(code="SI", name="Slovenia", flag="🇸🇮", dial="+386", price=0.32, stock=1300),
    dict(code="TN", name="Tunisia", flag="🇹🇳", dial="+216", price=0.24, stock=2100),
    dict(code="JO", name="Jordan", flag="🇯🇴", dial="+962", price=0.33, stock=1400),
    dict(code="PK", name="Pakistan", flag="🇵🇰", dial="+92", price=0.16, stock=8900),
    dict(code="BD", name="Bangladesh", flag="🇧🇩", dial="+880", price=0.15, stock=7600),
    dict(code="LK", name="Sri Lanka", flag="🇱🇰", dial="+94", price=0.19, stock=2300),
    dict(code="NP", name="Nepal", flag="🇳🇵", dial="+977", price=0.20, stock=1800),
    dict(code="UZ", name="Uzbekistan", flag="🇺🇿", dial="+998", price=0.23, stock=2900),
    dict(code="KE", name="Kenya", flag="🇰🇪", dial="+254", price=0.21, stock=3400),
    dict(code="GH", name="Ghana", flag="🇬🇭", dial="+233", price=0.23, stock=2500),
    dict(code="MA", name="Morocco", flag="🇲🇦", dial="+212", price=0.27, stock=3300),
    dict(code="DZ", name="Algeria", flag="🇩🇿", dial="+213", price=0.25, stock=2800),
    dict(code="IQ", name="Iraq", flag="🇮🇶", dial="+964", price=0.30, stock=1900),
    dict(code="LB", name="Lebanon", flag="🇱🇧", dial="+961", price=0.34, stock=1100),
    dict(code="ET", name="Ethiopia", flag="🇪🇹", dial="+251", price=0.22, stock=1700),
    dict(code="TZ", name="Tanzania", flag="🇹🇿", dial="+255", price=0.22, stock=1600),
    dict(code="UG", name="Uganda", flag="🇺🇬", dial="+256", price=0.23, stock=1500),
    dict(code="CL", name="Chile", flag="🇨🇱", dial="+56", price=0.26, stock=2900),
    dict(code="CO", name="Colombia", flag="🇨🇴", dial="+57", price=0.24, stock=4200),
    dict(code="PE", name="Peru", flag="🇵🇪", dial="+51", price=0.25, stock=2700),
    dict(code="EC", name="Ecuador", flag="🇪🇨", dial="+593", price=0.24, stock=1900),
    dict(code="CR", name="Costa Rica", flag="🇨🇷", dial="+506", price=0.36, stock=1100),
    dict(code="PA", name="Panama", flag="🇵🇦", dial="+507", price=0.34, stock=900),
    dict(code="PR", name="Puerto Rico", flag="🇵🇷", dial="+1", price=0.38, stock=800),
    dict(code="BA", name="Bosnia", flag="🇧🇦", dial="+387", price=0.28, stock=1200),
    dict(code="GE", name="Georgia", flag="🇬🇪", dial="+995", price=0.27, stock=1400),
    dict(code="AM", name="Armenia", flag="🇦🇲", dial="+374", price=0.25, stock=1100),
    dict(code="AZ", name="Azerbaijan", flag="🇦🇿", dial="+994", price=0.28, stock=1500),
    dict(code="KG", name="Kyrgyzstan", flag="🇰🇬", dial="+996", price=0.25, stock=900),
    dict(code="MN", name="Mongolia", flag="🇲🇳", dial="+976", price=0.30, stock=700),
    dict(code="KH", name="Cambodia", flag="🇰🇭", dial="+855", price=0.24, stock=1300),
    dict(code="MM", name="Myanmar", flag="🇲🇲", dial="+95", price=0.22, stock=1200),
]

SERVICES = [
    dict(slug="telegram", name="Telegram", factor=1.00, icon="✈️"),
    dict(slug="whatsapp", name="WhatsApp", factor=1.10, icon="💬"),
    dict(slug="google", name="Google", factor=1.30, icon="🔍"),
    dict(slug="instagram", name="Instagram", factor=1.00, icon="📸"),
    dict(slug="facebook", name="Facebook", factor=0.90, icon="📘"),
    dict(slug="tiktok", name="TikTok", factor=1.00, icon="🎵"),
    dict(slug="twitter", name="X (Twitter)", factor=1.00, icon="🐦"),
    dict(slug="discord", name="Discord", factor=1.00, icon="🎮"),
    dict(slug="steam", name="Steam", factor=1.10, icon="🕹️"),
    dict(slug="amazon", name="Amazon", factor=1.20, icon="📦"),
    dict(slug="uber", name="Uber", factor=1.20, icon="🚗"),
    dict(slug="viber", name="Viber", factor=0.90, icon="📞"),
    dict(slug="signal", name="Signal", factor=1.00, icon="🔒"),
    dict(slug="wechat", name="WeChat", factor=1.10, icon="💚"),
    dict(slug="microsoft", name="Microsoft", factor=1.10, icon="🪟"),
    dict(slug="apple", name="Apple", factor=1.40, icon="🍎"),
    dict(slug="snapchat", name="Snapchat", factor=1.00, icon="👻"),
    dict(slug="tinder", name="Tinder", factor=1.10, icon="🔥"),
    dict(slug="binance", name="Binance", factor=1.50, icon="🪙"),
    dict(slug="paypal", name="PayPal", factor=1.30, icon="💳"),
    dict(slug="netflix", name="Netflix", factor=1.20, icon="🎬"),
    dict(slug="spotify", name="Spotify", factor=1.10, icon="🎧"),
    dict(slug="reddit", name="Reddit", factor=1.00, icon="👽"),
    dict(slug="linkedin", name="LinkedIn", factor=1.10, icon="💼"),
    dict(slug="yahoo", name="Yahoo", factor=0.90, icon="📧"),
    dict(slug="vk", name="VK", factor=0.80, icon="🌐"),
    dict(slug="yandex", name="Yandex", factor=0.90, icon="🔎"),
    dict(slug="grab", name="Grab", factor=1.00, icon="🚕"),
    dict(slug="shopee", name="Shopee", factor=1.00, icon="🛍️"),
    dict(slug="ebay", name="eBay", factor=1.10, icon="🏷️"),
]

COUNTRY_MAP = {c["code"]: c for c in COUNTRIES}
SERVICE_MAP = {s["slug"]: s for s in SERVICES}

# --------------------------------------------------------------------------- #
#  Service <-> message matching
#  A message is only shown for the service it really belongs to, so picking
#  WhatsApp never shows Telegram/Facebook codes and so on.
# --------------------------------------------------------------------------- #

_EXTRA_KEYWORDS = {
    "google": ("google", "youtube"),
    "twitter": ("twitter",),
    "vk": ("vkontakte",),
    "tinder": ("tinder", "okcupid"),
    "wechat": ("wechat", "weixin"),
    "microsoft": ("microsoft",),
    "snapchat": ("snapchat",),
    "linkedin": ("linkedin",),
    "imo": ("imo",),
    "twilio": ("twilio",),
    "truecaller": ("truecaller",),
    "binance": ("binance",),
}

# Provider "catch-all" buckets: these accept messages from any sender.
_GENERIC_SERVICES = {"general", "other", "authmsg", "verify", "twverify", "iatsms", "sms"}


def service_keywords(slug):
    slug = (slug or "").strip().lower()
    if not slug:
        return set()
    kws = {slug}
    meta = SERVICE_MAP.get(slug)
    if meta:
        kws.add(str(meta["name"]).lower())
    kws.update(_EXTRA_KEYWORDS.get(slug, ()))
    return {k for k in kws if k and len(k) >= 3}


_ALL_KEYWORDS = {k: service_keywords(k)
                 for k in list(SERVICE_MAP.keys()) + list(_EXTRA_KEYWORDS.keys())}


def _detect_hits(hay):
    hay = (hay or "").lower()
    hits = set()
    for slug, kws in _ALL_KEYWORDS.items():
        for kw in kws:
            if re.search(r"\b%s\b" % re.escape(kw), hay):
                hits.add(slug)
                break
    return hits


def detect_services(sender, text):
    return _detect_hits("%s %s" % (sender or "", text or ""))


def message_matches_service(service, sender, text):
    """True only when the message belongs to the selected service."""
    s = (service or "").strip().lower()
    if not s or s in _GENERIC_SERVICES:
        return True
    # the message body is the most reliable signal
    text_hits = _detect_hits(text)
    if text_hits:
        return s in text_hits
    sender_hits = _detect_hits(sender)
    if sender_hits:
        return s in sender_hits
    if s == "twitter" and (sender or "").strip().lower() in ("x", "twitter"):
        return True
    hay = ("%s %s" % (sender or "", text or "")).lower()
    return any(re.search(r"\b%s\b" % re.escape(kw), hay) for kw in service_keywords(s))

FAQ = [
    ("How does a service like SMS-Activate for receiving SMS to virtual numbers operate?",
     "We have our own equipment that holds the SIM cards and our own software that we use to "
     "provide mobile numbers to customers to receive messages. When a customer sends a message "
     "to an acquired mobile number, it comes to the SIM card. Our software transmits it in the "
     "interface of our service."),
    ("What is a virtual number?",
     "This is an online mobile number that can be used without a SIM card. In our case, it is a "
     "mobile number that only belongs to our service for activation using text messages — you can "
     "use it to register on any website or app without exposing your personal number."),
    ("Where can I use my virtual mobile numbers?",
     "Anywhere a real phone number is accepted: messengers, social networks, marketplaces, "
     "financial services, games and forums. If the service asks for an SMS confirmation code, you "
     "can receive it on a virtual number."),
    ("Will I be given a SIM card with a virtual number linked to it?",
     "No. A virtual number works entirely in our interface — there is no physical SIM card to "
     "deliver. The number is assigned to your order instantly and the SMS messages appear on the "
     "number screen."),
    ("Will someone access my number when the 15-minute window ends?",
     "Once the 15-minute window is over the number is returned to the pool and may be assigned to "
     "another user. Messages that arrived during your order stay available while it is active — "
     "after that they are removed."),
    ("What is a 15-minute number (to receive messages from one website)?",
     "A 15-minute number works for 15 minutes and accepts messages from the single service you "
     "selected when ordering. It is free and is meant for a single registration."),
    ("What happens if I cannot receive SMS?",
     "You can cancel the number from the number screen and the amount is returned to your balance. "
     "Then simply try a different country or service — prices differ per country."),
    ("What can I do if I don't receive a text message?",
     "Wait a little and check the number screen again — codes usually arrive in 5–20 seconds. If "
     "the code does not arrive, cancel the order for a refund and try another number."),
    ("Can I test your service for receiving messages for online activation?",
     "Yes. Create an account — a demo balance is added so you can order a number, receive a test "
     "message and make sure the flow works for you."),
]

REVIEWS = [
    ("Daniel R.", "United States", 5, "Numbers are delivered instantly and the SMS arrives in seconds. Registered on Telegram in under a minute."),
    ("Sofia M.", "Germany", 5, "Been using it for my testing work. Prices are fair, refund on cancel works exactly as described."),
    ("Arjun P.", "India", 5, "Cheapest 15-minute numbers I found, and the interface keeps the code right in front of you."),
    ("Lukas K.", "Austria", 4, "Works great for most services. Some countries run out of stock at night — just pick another one."),
    ("Andrew T.", "United Kingdom", 5, "The API is simple to wire into a script. Ordered 50 numbers without a single failure."),
    ("Mei L.", "Singapore", 4, "Got a number in one tap and the code arrived in seconds. Being free makes it even better."),
]

SMS_TEMPLATES = [
    "{name}: Your code is {code}. Do not share it with anyone.",
    "Your {name} verification code: {code}",
    "{name}: {code} - your one-time password. Valid for 10 minutes.",
    "Your {name} code is {code}. Never give this code to anyone.",
    "{name}: {code} is your confirmation code.",
]

# Numbers used by the animated panel in the hero (name, text)
HERO_SMS = [
    ("WeChat", "Verification code (003835) may only be used once to verify mobile number."),
    ("Google", "G-585019 is your Google verification code."),
    ("LINE", "Please enter 493425 into LINE within the next 30 mins. JFoQLtyexga"),
    ("Netflix", "Your Netflix verification code is 295206."),
    ("Amazon", "Your Amazon Web Services (AWS) verification code is: 8732"),
    ("Proton", "Your Proton verification code is: 287911"),
    ("AliExpress", "Verification Code: 561318. Valid for 5 minutes."),
    ("Tinder", "Your OkCupid code is 449940 Don't share"),
    ("Instagram", "Use 645 829 to verify your Instagram account."),
    ("eBay", "Your one-time eBay PIN is 8905"),
    ("Taobao", "Verification Code: 561318. Valid for 5 minutes"),
    ("WhatsApp", "Code for: 211-326"),
    ("Facebook", "Use 645 829 to verify your Facebook account."),
    ("Uber", "Code Uber : 1597"),
    ("Steam", "Use code 26236 to confirm your phone on Steam"),
]

# Free numbers shown in the "Try our free virtual numbers" widget.
# Each entry: country slug/name/flag/dial + a list of numbers, each with messages.
FREE_NUMBERS = [
    dict(slug="austria", name="Austria", flag="🇦🇹", dial="+43", numbers=[
        dict(number="+43 670 556 0184", service="Telegram", msgs=[
            ("Telegram", "Your Telegram code is 48213. Do not give this code to anyone.", "2 min ago")]),
        dict(number="+43 664 220 3311", service="Google", msgs=[
            ("Google", "G-728401 is your Google verification code.", "8 min ago")]),
    ]),
    dict(slug="belgium", name="Belgium", flag="🇧🇪", dial="+32", numbers=[
        dict(number="+32 470 12 34 56", service="WhatsApp", msgs=[
            ("WhatsApp", "Your WhatsApp verification code is 530-214. Enter it to continue.", "4 min ago")]),
        dict(number="+32 485 90 11 08", service="Instagram", msgs=[
            ("Instagram", "903 145 is your Instagram code. Don't share it with anyone.", "12 min ago")]),
    ]),
    dict(slug="bulgaria", name="Bulgaria", flag="🇧🇬", dial="+359", numbers=[
        dict(number="+359 87 654 3210", service="Discord", msgs=[
            ("Discord", "Your Discord verification code: 901233", "6 min ago")]),
    ]),
    dict(slug="czech", name="Czech", flag="🇨🇿", dial="+420", numbers=[
        dict(number="+420 605 123 456", service="TikTok", msgs=[
            ("TikTok", "Your TikTok code is 719302. It expires in 5 minutes.", "3 min ago")]),
        dict(number="+420 777 456 789", service="Steam", msgs=[
            ("Steam", "Use code 26236 to confirm your phone on Steam", "15 min ago")]),
    ]),
    dict(slug="denmark", name="Denmark", flag="🇩🇰", dial="+45", numbers=[
        dict(number="+45 31 12 44 87", service="Twitter", msgs=[
            ("X", "Your X confirmation code is 718930.", "5 min ago")]),
    ]),
    dict(slug="france", name="France", flag="🇫🇷", dial="+33", numbers=[
        dict(number="+33 6 42 55 10 84", service="Google", msgs=[
            ("Google", "G-509384 is your Google verification code.", "1 min ago")]),
        dict(number="+33 7 88 20 41 63", service="Telegram", msgs=[
            ("Telegram", "Your Telegram code is 913505. Do not give this code to anyone.", "7 min ago")]),
    ]),
    dict(slug="germany", name="Germany", flag="🇩🇪", dial="+49", numbers=[
        dict(number="+49 151 2345 6789", service="Google", msgs=[
            ("Google", "G-728401 is your Google verification code.", "6 min ago")]),
        dict(number="+49 176 9876 5432", service="WhatsApp", msgs=[
            ("WhatsApp", "Your WhatsApp verification code is 118-904. Enter it to continue.", "10 min ago")]),
    ]),
    dict(slug="hongkong", name="Hong Kong", flag="🇭🇰", dial="+852", numbers=[
        dict(number="+852 5102 4488", service="WeChat", msgs=[
            ("WeChat", "Verification code (003835) may only be used once to verify mobile number.", "9 min ago")]),
    ]),
    dict(slug="ireland", name="Ireland", flag="🇮🇪", dial="+353", numbers=[
        dict(number="+353 85 123 4567", service="Amazon", msgs=[
            ("Amazon", "Your Amazon verification code is: 8732", "11 min ago")]),
    ]),
    dict(slug="italy", name="Italy", flag="🇮🇹", dial="+39", numbers=[
        dict(number="+39 328 456 7890", service="Tinder", msgs=[
            ("Tinder", "Your OkCupid code is 449940 Don't share", "13 min ago")]),
    ]),
    dict(slug="netherlands", name="Netherlands", flag="🇳🇱", dial="+31", numbers=[
        dict(number="+31 6 1234 5678", service="Facebook", msgs=[
            ("Facebook", "Use 645 829 to verify your Facebook account.", "4 min ago")]),
    ]),
    dict(slug="poland", name="Poland", flag="🇵🇱", dial="+48", numbers=[
        dict(number="+48 512 345 678", service="Discord", msgs=[
            ("Discord", "Your Discord verification code: 901233", "9 min ago")]),
        dict(number="+48 600 112 233", service="Steam", msgs=[
            ("Steam", "Use code 26236 to confirm your phone on Steam", "18 min ago")]),
    ]),
    dict(slug="portugal", name="Portugal", flag="🇵🇹", dial="+351", numbers=[
        dict(number="+351 912 345 678", service="Netflix", msgs=[
            ("Netflix", "Your Netflix verification code is 295206.", "14 min ago")]),
    ]),
    dict(slug="spain", name="Spain", flag="🇪🇸", dial="+34", numbers=[
        dict(number="+34 612 345 678", service="LINE", msgs=[
            ("LINE", "Please enter 493425 into LINE within the next 30 mins. JFoQLtyexga", "16 min ago")]),
    ]),
    dict(slug="sweden", name="Sweden", flag="🇸🇪", dial="+46", numbers=[
        dict(number="+46 70 123 45 67", service="AliExpress", msgs=[
            ("AliExpress", "Verification Code: 561318. Valid for 5 minutes.", "19 min ago")]),
    ]),
    dict(slug="switzerland", name="Switzerland", flag="🇨🇭", dial="+41", numbers=[
        dict(number="+41 78 123 45 67", service="Uber", msgs=[
            ("Uber", "Code Uber : 1597", "21 min ago")]),
    ]),
    dict(slug="britain", name="Britain", flag="🇬🇧", dial="+44", numbers=[
        dict(number="+44 7700 900431", service="WhatsApp", msgs=[
            ("WhatsApp", "Your WhatsApp verification code is 530-214. Enter it to continue.", "4 min ago")]),
        dict(number="+44 7700 900982", service="eBay", msgs=[
            ("eBay", "Your one-time eBay PIN is 8905", "22 min ago")]),
    ]),
    dict(slug="usa", name="USA", flag="🇺🇸", dial="+1", numbers=[
        dict(number="+1 213 555 0184", service="Telegram", msgs=[
            ("Telegram", "Your Telegram code is 48213. Do not give this code to anyone.", "2 min ago")]),
        dict(number="+1 415 555 0142", service="Google", msgs=[
            ("Google", "G-509384 is your Google verification code.", "7 min ago")]),
    ]),
]

FREE_MAP = {f["slug"]: f for f in FREE_NUMBERS}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    balance REAL NOT NULL DEFAULT 100.0,
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS orders(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    phone TEXT NOT NULL,
    country TEXT NOT NULL,
    service TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'once',
    days INTEGER NOT NULL DEFAULT 1,
    price REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'active',
    created_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL,
    rid TEXT DEFAULT '',
    range_code TEXT DEFAULT '',
    api_order_id TEXT DEFAULT '',
    api_country TEXT DEFAULT '',
    last_otp TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS messages(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS settings(
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS free_numbers(
    number TEXT PRIMARY KEY,
    service TEXT NOT NULL DEFAULT '',
    country TEXT NOT NULL DEFAULT '',
    rid TEXT NOT NULL DEFAULT '',
    order_id TEXT NOT NULL DEFAULT '',
    created_at INTEGER NOT NULL,
    last_otp TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS free_messages(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    number TEXT NOT NULL,
    sender TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_messages_order ON messages(order_id);
CREATE INDEX IF NOT EXISTS idx_free_messages_number ON free_messages(number);
"""


# --------------------------------------------------------------------------- #
#  Database helpers
# --------------------------------------------------------------------------- #

def _migrate_orders(con):
    """Add columns that older databases are missing."""
    cols = {r[1] for r in con.execute("PRAGMA table_info(orders)").fetchall()}
    wanted = [
        ("rid", "TEXT DEFAULT ''"),
        ("range_code", "TEXT DEFAULT ''"),
        ("api_order_id", "TEXT DEFAULT ''"),
        ("api_country", "TEXT DEFAULT ''"),
        ("last_otp", "TEXT DEFAULT ''"),
    ]
    for name, ddl in wanted:
        if name not in cols:
            con.execute("ALTER TABLE orders ADD COLUMN %s %s" % (name, ddl))


def _migrate_users(con):
    cols = {r[1] for r in con.execute("PRAGMA table_info(users)").fetchall()}
    if "blocked" not in cols:
        con.execute("ALTER TABLE users ADD COLUMN blocked INTEGER DEFAULT 0")


def _seed_admin(con):
    """Default admin login: admin / Admin@123 (change it in /admin/settings)."""
    row = con.execute("SELECT value FROM settings WHERE key = 'admin_user'").fetchone()
    if not row or not row[0]:
        con.execute("INSERT OR REPLACE INTO settings(key, value) VALUES('admin_user', 'admin')")
    row = con.execute("SELECT value FROM settings WHERE key = 'admin_pass_hash'").fetchone()
    if not row or not row[0]:
        con.execute("INSERT OR REPLACE INTO settings(key, value) VALUES('admin_pass_hash', ?)",
                    (generate_password_hash("Admin@123"),))
    # the site is free by default — rent/paid mode has been removed
    row = con.execute("SELECT value FROM settings WHERE key = 'free_mode'").fetchone()
    if not row:
        con.execute("INSERT OR REPLACE INTO settings(key, value) VALUES('free_mode', '1')")


def init_db():
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA)
    _migrate_orders(con)
    _migrate_users(con)
    _seed_admin(con)
    con.commit()
    con.close()


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


# --------------------------------------------------------------------------- #
#  Settings (everything the admin panel can change lives in the settings table)
# --------------------------------------------------------------------------- #

def get_setting(key, default=None):
    try:
        row = db().execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    except sqlite3.Error:
        return default
    if row is None or row["value"] is None:
        return default
    return row["value"]


def put_setting(key, value):
    db().execute(
        "INSERT INTO settings(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, str(value)),
    )
    db().commit()


def get_list_setting(key):
    raw = get_setting(key)
    if not raw:
        return []
    try:
        val = json.loads(raw)
    except ValueError:
        return []
    return val if isinstance(val, list) else []


def get_dict_setting(key):
    raw = get_setting(key)
    if not raw:
        return {}
    try:
        val = json.loads(raw)
    except ValueError:
        return {}
    return val if isinstance(val, dict) else {}


def current_user():
    uid = session.get("uid")
    if not uid:
        return None
    return db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()


# --------------------------------------------------------------------------- #
#  Number provider client (live numbers + incoming OTP)
# --------------------------------------------------------------------------- #

_ax_cache = {"ts": 0.0, "services": [], "error": None}
_AX_SERVICES_TTL = 25
_otp_poll_gate = {}


def ax_api_key():
    key = (os.environ.get("AX_API_KEY") or "").strip()
    if key:
        return key
    try:
        row = db().execute("SELECT value FROM settings WHERE key = 'ax_api_key'").fetchone()
        if row and (row["value"] or "").strip():
            return row["value"].strip()
    except sqlite3.Error:
        pass
    path = os.path.join(BASE_DIR, "api_key.txt")
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                key = fh.read().strip()
            if key:
                return key
        except OSError:
            pass
    return AX_DEFAULT_KEY


def set_ax_api_key(key):
    db().execute(
        "INSERT INTO settings(key, value) VALUES('ax_api_key', ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key.strip(),),
    )
    db().commit()
    _ax_cache.update(ts=0.0, services=[], error=None)
    _pool_cache.update(ts=0.0, data=None)


def ax_request(method, path, timeout=15, **kw):
    url = "%s/%s" % (AX_BASE_URL, path.lstrip("/"))
    headers = kw.pop("headers", {}) or {}
    headers.setdefault("User-Agent", AX_UA)
    headers.setdefault("Accept", "application/json")
    try:
        resp = requests.request(method, url, headers=headers, timeout=timeout, **kw)
    except requests.RequestException:
        return None, "network error"
    try:
        data = resp.json()
    except ValueError:
        return None, "bad response (%s)" % resp.status_code
    if resp.status_code == 401:
        return None, "api key rejected"
    if resp.status_code != 200:
        return None, "upstream %s" % resp.status_code
    return data, None


def ax_services(force=False):
    now = time.time()
    if not force and _ax_cache["services"] and now - _ax_cache["ts"] < _AX_SERVICES_TTL:
        return _ax_cache["services"], None
    data, err = ax_request("GET", "liveaccess", timeout=20, params={"api_key": ax_api_key()})
    if err:
        _ax_cache["error"] = err
        return [], err
    raw = ((data or {}).get("data") or {}).get("services") or []
    merged = {}
    for s in raw:
        sid = str(s.get("sid") or "").strip()
        if not sid:
            continue
        item = merged.setdefault(sid.lower(), {"sid": sid, "ranges": []})
        for rng in s.get("ranges") or []:
            if rng not in item["ranges"]:
                item["ranges"].append(rng)
    services = sorted(merged.values(), key=lambda x: x["sid"].lower())
    _ax_cache.update(ts=now, services=services, error=None)
    return services, None


def ax_allocate(rid):
    data, err = ax_request("POST", "getnumber", timeout=25,
                           json={"api_key": ax_api_key(), "rid": rid})
    if err:
        return None, err
    if not isinstance(data, dict) or data.get("status") != "success" or not data.get("number"):
        return None, "number unavailable"
    return data, None


def ax_otp(number):
    if not number:
        return None, "no number"
    return ax_request("GET", "otp", timeout=10, params={"number": number})


_pool_cache = {"ts": 0.0, "data": None}


def ax_pool(force=False):
    now = time.time()
    if not force and _pool_cache["data"] is not None and now - _pool_cache["ts"] < 30:
        return _pool_cache["data"], None
    data, err = ax_request("GET", "success_otp", timeout=10,
                           params={"api_key": ax_api_key()})
    if not err:
        _pool_cache.update(ts=now, data=data)
    return data, err


# ---- mapping between number ranges and countries ----

# Extra dial codes that show up in live number ranges but are not in the
# pricing catalogue above. Used only to label a range with its country.
_EXTRA_COUNTRIES = [
    dict(code="CI", name="Ivory Coast", flag="🇨🇮", dial="+225", price=0.26, stock=0),
    dict(code="TG", name="Togo", flag="🇹🇬", dial="+228", price=0.24, stock=0),
    dict(code="MG", name="Madagascar", flag="🇲🇬", dial="+261", price=0.25, stock=0),
    dict(code="BJ", name="Benin", flag="🇧🇯", dial="+229", price=0.24, stock=0),
    dict(code="GN", name="Guinea", flag="🇬🇳", dial="+224", price=0.24, stock=0),
    dict(code="SL", name="Sierra Leone", flag="🇸🇱", dial="+232", price=0.24, stock=0),
    dict(code="AF", name="Afghanistan", flag="🇦🇫", dial="+93", price=0.20, stock=0),
    dict(code="CM", name="Cameroon", flag="🇨🇲", dial="+237", price=0.25, stock=0),
    dict(code="ML", name="Mali", flag="🇲🇱", dial="+223", price=0.24, stock=0),
    dict(code="ME", name="Montenegro", flag="🇲🇪", dial="+382", price=0.28, stock=0),
    dict(code="ZM", name="Zambia", flag="🇿🇲", dial="+260", price=0.24, stock=0),
    dict(code="SY", name="Syria", flag="🇸🇾", dial="+963", price=0.28, stock=0),
    dict(code="ZW", name="Zimbabwe", flag="🇿🇼", dial="+263", price=0.25, stock=0),
    dict(code="MZ", name="Mozambique", flag="🇲🇿", dial="+258", price=0.24, stock=0),
    dict(code="MW", name="Malawi", flag="🇲🇼", dial="+265", price=0.24, stock=0),
    dict(code="MV", name="Maldives", flag="🇲🇻", dial="+960", price=0.28, stock=0),
    dict(code="SD", name="Sudan", flag="🇸🇩", dial="+249", price=0.25, stock=0),
    dict(code="YE", name="Yemen", flag="🇾🇪", dial="+967", price=0.26, stock=0),
    dict(code="HN", name="Honduras", flag="🇭🇳", dial="+504", price=0.30, stock=0),
    dict(code="BI", name="Burundi", flag="🇧🇮", dial="+257", price=0.24, stock=0),
    dict(code="NA", name="Namibia", flag="🇳🇦", dial="+264", price=0.27, stock=0),
    dict(code="AW", name="Aruba", flag="🇦🇼", dial="+297", price=0.32, stock=0),
    dict(code="MR", name="Mauritania", flag="🇲🇷", dial="+222", price=0.24, stock=0),
    dict(code="LY", name="Libya", flag="🇱🇾", dial="+218", price=0.27, stock=0),
    dict(code="AO", name="Angola", flag="🇦🇴", dial="+244", price=0.26, stock=0),
    dict(code="LS", name="Lesotho", flag="🇱🇸", dial="+266", price=0.25, stock=0),
    dict(code="ER", name="Eritrea", flag="🇪🇷", dial="+291", price=0.25, stock=0),
    dict(code="CD", name="DR Congo", flag="🇨🇩", dial="+243", price=0.25, stock=0),
    dict(code="PM", name="Saint Pierre", flag="🇵🇲", dial="+508", price=0.34, stock=0),
    dict(code="TJ", name="Tajikistan", flag="🇹🇯", dial="+992", price=0.25, stock=0),
    dict(code="TM", name="Turkmenistan", flag="🇹🇲", dial="+993", price=0.26, stock=0),
    dict(code="KG", name="Kyrgyzstan", flag="🇰🇬", dial="+996", price=0.25, stock=0),
]

_ALL_COUNTRIES = list(COUNTRIES) + [c for c in _EXTRA_COUNTRIES if c["code"] not in COUNTRY_MAP]
_DIAL_SORTED = sorted(_ALL_COUNTRIES, key=lambda c: len(str(c["dial"]).lstrip("+")), reverse=True)
COUNTRIES_BY_NAME = {c["name"].lower(): c for c in _ALL_COUNTRIES}
OTHER_COUNTRY = dict(code="XX", name="International", flag="🌍", dial="", price=0.30, stock=0)


def rid_from_range(rng):
    rng = (rng or "").strip()
    return rng[:-3] if rng.upper().endswith("XXX") else rng


def country_for_range(rng):
    digits = re.sub(r"\D", "", rng or "")
    for c in _DIAL_SORTED:
        d = str(c["dial"]).lstrip("+")
        if d and digits.startswith(d):
            return c
    return OTHER_COUNTRY


def country_for_order(order):
    keys = order.keys()
    code = order["country"] if "country" in keys else ""
    if code and code in COUNTRY_MAP:
        return COUNTRY_MAP[code]
    name = (order["api_country"] if "api_country" in keys else "") or code or ""
    hit = COUNTRIES_BY_NAME.get(str(name).strip().lower())
    if hit:
        return hit
    hit = country_for_range(order["rid"] if "rid" in keys else "")
    if hit is not OTHER_COUNTRY:
        return hit
    fallback = dict(OTHER_COUNTRY)
    fallback["name"] = str(name) or OTHER_COUNTRY["name"]
    return fallback


def service_catalog(force=False):
    api, err = ax_services(force)
    hidden = set(get_list_setting("hidden_services"))
    overrides = get_dict_setting("service_overrides")
    out = []
    for s in api:
        slug = s["sid"].lower()
        if slug in hidden:
            continue
        meta = SERVICE_MAP.get(slug)
        ov = overrides.get(slug) or {}
        out.append(dict(
            sid=s["sid"], slug=slug,
            name=ov.get("name") or (meta["name"] if meta else s["sid"]),
            icon=ov.get("icon") or (meta["icon"] if meta else "📱"),
            factor=meta["factor"] if meta else 1.0,
            ranges=s["ranges"], range_count=len(s["ranges"]),
        ))
    out.sort(key=lambda s: (-s["range_count"], s["name"].lower()))
    if not out:
        out = [dict(sid=s["name"], slug=s["slug"], name=s["name"], icon=s["icon"],
                    factor=s["factor"], ranges=[], range_count=0)
               for s in SERVICES if s["slug"] not in hidden]
    return out, err


def find_service(sid, force=False):
    services, err = service_catalog(force)
    want = (sid or "").strip().lower()
    for s in services:
        if s["slug"] == want or s["sid"].lower() == want:
            return s, services, err
    return (services[0] if services else None), services, err


def home_service_choice(services):
    """The service the admin picked for the home page (falls back to the
    service with the most ranges)."""
    slug = (get_setting("home_service", "") or "").strip().lower()
    if slug:
        for s in services or []:
            if s["slug"] == slug or s["sid"].lower() == slug:
                return s
    return services[0] if services else None


# --------------------------------------------------------------------------- #
#  Business logic helpers
# --------------------------------------------------------------------------- #

def pricing_config():
    """Admin-controlled pricing: free mode, global multiplier and fixed price."""
    try:
        free = str(get_setting("free_mode", "1")).strip().lower() in ("1", "true", "on", "yes")
        mult = float(get_setting("price_multiplier", "1") or 1)
        once = float(get_setting("fixed_price_once", "0") or 0)
    except (TypeError, ValueError, sqlite3.Error):
        free, mult, once = True, 1.0, 0.0
    if mult <= 0:
        mult = 1.0
    return dict(free=free, multiplier=mult, fixed_once=max(0.0, once))


def price_for(country, service):
    cfg = pricing_config()
    if cfg["free"]:
        return 0.0
    base = round(float(country["price"]) * float(service["factor"]), 2)
    fixed = cfg["fixed_once"]
    if fixed > 0:
        base = fixed
    return round(base * cfg["multiplier"], 2)


def ensure_messages(order):
    """Fetch the newest SMS for this order from the provider (throttled)."""
    if order["status"] != "active":
        return
    if int(time.time()) > int(order["expires_at"]):
        return
    phone = order["phone"]
    if not phone:
        return
    oid = order["id"]
    now = time.time()
    if now - _otp_poll_gate.get(oid, 0.0) < 4:
        return
    _otp_poll_gate[oid] = now

    data, err = ax_otp(phone)
    if err or not isinstance(data, dict):
        return
    text = (data.get("full_msg") or "").strip()
    if not text:
        return
    # keep services separate: only the code from the ordered service is stored
    if not message_matches_service(order["service"], data.get("sender") or "", text):
        return
    last = (order["last_otp"] or "") if "last_otp" in order.keys() else ""
    if text == last:
        return
    db().execute(
        "INSERT INTO messages(order_id, text, created_at) VALUES(?,?,?)",
        (oid, text, int(time.time())),
    )
    db().execute("UPDATE orders SET last_otp = ? WHERE id = ?", (text, oid))
    db().commit()


def order_seconds_left(order):
    return int(order["expires_at"] - time.time())


def free_pool_rows(service=None):
    """Recent OTPs from the provider's public success list."""
    pool, err = ax_pool()
    rows = []
    otps = pool.get("otps") if isinstance(pool, dict) else None
    if not err and otps:
        for o in otps:
            number = str(o.get("number") or "").strip()
            if not number:
                continue
            sender = o.get("sender") or "SMS"
            text = o.get("text") or ""
            if service and not message_matches_service(service, sender, text):
                continue
            rows.append(dict(
                number=number,
                country=country_for_range(number),
                sender=sender,
                text=text,
                code=o.get("code") or "",
                time=o.get("time") or "",
            ))
    return rows, err


def _pool_numbers_by_country():
    """Live public numbers from the provider pool, grouped by country code."""
    pool, err = ax_pool()
    groups = {}
    otps = (pool or {}).get("otps") if isinstance(pool, dict) else None
    if not err and otps:
        for o in otps:
            number = str(o.get("number") or "").strip()
            if not number:
                continue
            code = country_for_range(number)["code"]
            bucket = groups.setdefault(code, {})
            item = bucket.setdefault(number, dict(number=number, msgs=[]))
            item["msgs"].append(dict(
                sender=o.get("sender") or "SMS",
                text=o.get("text") or "",
                when=o.get("time") or "",
            ))
    return groups, err


def _generated_numbers(country, service, limit=4, fresh=False):
    """Free numbers built from the live ranges of this country + service.
    Stable between polls (same range -> same number); `fresh` shuffles them."""
    out = []
    salt = str(random.random()) if fresh else ""
    for rng in (service.get("ranges") or []):
        if country_for_range(rng)["code"] != country["code"]:
            continue
        base = rng[:-3] if rng.upper().endswith("XXX") else rng
        seed = "%s|%s|%s" % (rng, service.get("slug") or "", salt)
        h = hashlib.md5(seed.encode("utf-8")).hexdigest()
        out.append(base + "".join(str(int(h[i], 16) % 10) for i in range(3)))
        if len(out) >= limit:
            break
    return out


def _free_number_msgs(number):
    rows = db().execute(
        "SELECT sender, text, created_at FROM free_messages WHERE number = ? ORDER BY id", (number,)
    ).fetchall()
    return [
        dict(sender=r["sender"] or "SMS", text=r["text"],
             when=time.strftime("%H:%M:%S", time.localtime(int(r["created_at"]))))
        for r in rows
    ]


def poll_free_number(number):
    """Fetch the newest SMS for a number generated by the New Number API."""
    if not number:
        return []
    key = "free:" + number
    now = time.time()
    if now - _otp_poll_gate.get(key, 0.0) >= 4:
        _otp_poll_gate[key] = now
        data, err = ax_otp(number)
        if not err and isinstance(data, dict):
            texts = []
            items = data.get("messages") or data.get("msgs")
            if isinstance(items, list):
                for it in items:
                    if isinstance(it, dict):
                        t = str(it.get("full_msg") or it.get("text") or it.get("msg") or "").strip()
                        if t:
                            texts.append((str(it.get("sender") or "SMS"), t))
            t = str(data.get("full_msg") or data.get("msg") or data.get("text") or "").strip()
            if t:
                texts.append((str(data.get("sender") or "SMS"), t))
            for sender, text in texts:
                hit = db().execute(
                    "SELECT 1 FROM free_messages WHERE number = ? AND text = ?", (number, text)
                ).fetchone()
                if not hit:
                    db().execute(
                        "INSERT INTO free_messages(number, sender, text, created_at) VALUES(?,?,?,?)",
                        (number, sender, text, int(time.time())),
                    )
            db().commit()
    return _free_number_msgs(number)


def _recent_free_numbers(country_code, service_slug, limit=3):
    cutoff = int(time.time()) - 3600
    return db().execute(
        "SELECT * FROM free_numbers WHERE country = ? AND service = ? AND created_at >= ? "
        "ORDER BY created_at DESC LIMIT ?",
        (country_code, service_slug, cutoff, limit),
    ).fetchall()


def allocate_free_number(svc, country):
    """Pick a range of this country/service and allocate a brand-new number
    through the provider's New Number API."""
    ranges = [r for r in (svc.get("ranges") or [])
              if country_for_range(r)["code"] == country["code"]]
    if not ranges:
        return None, "No ranges for this country"
    random.shuffle(ranges)
    last_err = "Number unavailable"
    for rng in ranges[:4]:
        rid = rid_from_range(rng)
        alloc, err = ax_allocate(rid)
        if err or not alloc:
            last_err = err or "Number unavailable"
            continue
        phone = str(alloc.get("number") or "").strip()
        if not phone:
            continue
        now = int(time.time())
        db().execute(
            "INSERT INTO free_numbers(number, service, country, rid, order_id, created_at, last_otp) "
            "VALUES(?,?,?,?,?,?,?) ON CONFLICT(number) DO UPDATE SET service=excluded.service, "
            "country=excluded.country, rid=excluded.rid, order_id=excluded.order_id, "
            "created_at=excluded.created_at",
            (phone, svc["slug"], country["code"], rid, str(alloc.get("order_id") or ""), now, ""),
        )
        db().execute("DELETE FROM free_numbers WHERE created_at < ?", (now - 2 * 86400,))
        db().execute("DELETE FROM free_messages WHERE created_at < ?", (now - 2 * 86400,))
        db().commit()
        return dict(number=phone, service=svc["name"], live=True, kind="new", msgs=[]), None
    return None, last_err


def create_free_order(svc, country, user_id=None):
    """Allocate a fresh number through the provider API and open a free
    15-minute order — used by the home page country cards."""
    ranges = [r for r in (svc.get("ranges") or [])
              if country_for_range(r)["code"] == country["code"]]
    if not ranges:
        return None, "No ranges for this country"
    random.shuffle(ranges)
    last_err = "Number unavailable"
    for rng in ranges[:4]:
        rid = rid_from_range(rng)
        alloc, err = ax_allocate(rid)
        if err or not alloc:
            last_err = err or "Number unavailable"
            continue
        phone = str(alloc.get("number") or "").strip()
        if not phone:
            continue
        api_country = str(alloc.get("country") or "").strip()
        ctry = COUNTRIES_BY_NAME.get(api_country.lower()) or country
        now = int(time.time())
        cur = db().execute(
            """INSERT INTO orders(user_id, phone, country, service, mode, days, price, status,
                                  created_at, expires_at, rid, range_code, api_order_id,
                                  api_country, last_otp)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (user_id, phone, ctry["code"], svc["slug"], "once", 1, 0.0, "active",
             now, now + 15 * 60, rid, rid + "XXX", str(alloc.get("order_id") or ""),
             api_country or ctry["name"], ""),
        )
        db().commit()
        return cur.lastrowid, None
    return None, last_err


def widget_countries(service):
    """Countries of a service, the ones with the most ranges come first."""
    hidden = set(get_list_setting("hidden_countries"))
    groups = {}
    for rng in (service.get("ranges") or []) if service else []:
        c = country_for_range(rng)
        if c["code"] in hidden:
            continue
        g = groups.get(c["code"])
        if g is None:
            g = dict(code=c["code"], slug=c["code"].lower(), name=c["name"],
                     flag=c["flag"], dial=c["dial"], count=0, ranges=[])
            groups[c["code"]] = g
        g["count"] += 1
        g["ranges"].append(rng)
    rows = sorted(groups.values(), key=lambda g: (-g["count"], g["name"].lower()))
    for g in rows:
        g["ranges"].sort()
    return rows


def widget_payload(service_slug=None, country_code=None, number=None, fresh=False):
    """Data for the "Try our free virtual numbers" widget + live polling."""
    services, err = service_catalog()
    svc = None
    want = (service_slug or "").strip().lower()
    for s in services:
        if s["slug"] == want:
            svc = s
            break
    if svc is None and services:
        svc = home_service_choice(services)

    countries = widget_countries(svc) if svc else []
    cur = None
    cc = (country_code or "").strip().upper()
    for c in countries:
        if c["code"] == cc:
            cur = c
            break
    if cur is None and countries:
        cur = countries[0]

    numbers = []
    if cur and svc:
        new_rows = []
        want_num = (number or "").strip()
        for row in _recent_free_numbers(cur["code"], svc["slug"], limit=3):
            msgs = (poll_free_number(row["number"]) if row["number"] == want_num
                    else _free_number_msgs(row["number"]))
            new_rows.append(dict(number=row["number"], service=svc["name"], live=True,
                                 kind="new", msgs=msgs))

        pool, _perr = _pool_numbers_by_country()
        live_rows = []
        for num, item in pool.get(cur["code"], {}).items():
            if any(n["number"] == num for n in new_rows):
                continue
            msgs = [m for m in item["msgs"]
                    if message_matches_service(svc["slug"], m["sender"], m["text"])]
            if msgs:
                live_rows.append(dict(number=num, service=svc["name"], live=True,
                                      kind="live", msgs=msgs))
        live_rows.sort(key=lambda n: n["number"])

        old_rows = []
        if (not live_rows and not new_rows) or fresh:
            for n in _generated_numbers(cur, svc, fresh=fresh):
                old_rows.append(dict(number=n, service=svc["name"], live=False,
                                     kind="old", msgs=[]))

        numbers = (new_rows + live_rows + old_rows)[:12]
    picked = number if any(n["number"] == number for n in numbers) else (
        numbers[0]["number"] if numbers else "")

    return dict(
        ok=True,
        provider_ok=err is None,
        services=[dict(slug=s["slug"], name=s["name"], icon=s["icon"],
                       range_count=s["range_count"]) for s in services[:60]],
        service=(dict(slug=svc["slug"], name=svc["name"], icon=svc["icon"],
                      range_count=svc["range_count"]) if svc else None),
        countries=[dict(code=c["code"], slug=c["slug"], name=c["name"], flag=c["flag"],
                        dial=c["dial"], count=c["count"]) for c in countries],
        country=(dict(code=cur["code"], slug=cur["slug"], name=cur["name"], flag=cur["flag"],
                      dial=cur["dial"], count=cur["count"]) if cur else None),
        numbers=numbers,
        number=picked,
    )

# --------------------------------------------------------------------------- #
#  CSS
# --------------------------------------------------------------------------- #

CSS = r"""
:root{
  --brand-50:#eff6ff; --brand-100:#eaf2fe; --brand-200:#d3e4fd; --brand-300:#b9ddff;
  --brand-400:#6bb8ff; --brand-500:#389fff; --brand-600:#1890ff; --brand-700:#096dd9;
  --brand-800:#0050b3; --brand-900:#194670; --brand-950:#172554;
  --blue-10:#f7f9fc;
  --g50:#f9fafb; --g100:#f3f4f6; --g200:#d1d5db; --g300:#c9d0da; --g400:#99a1af;
  --g500:#6a7282; --g600:#4a5565; --g700:#364153; --g800:#1e2939; --g900:#101828;
  --green-100:#dcfce7; --green-500:#22c55e;
  --bg:#ffffff; --text:#364153; --muted:#6a7282; --card:#ffffff;
  --line:#d1d5db; --line-soft:#eef1f5; --soft:#f7f9fc;
  --shadow-sm:0 1px 2px rgba(16,24,40,.05);
  --shadow-md:0 6px 12px rgba(23,37,84,.08);
}
html[data-theme="dark"]{
  --bg:#0a0d12; --text:#c6d0dd; --muted:#8e9aab; --card:#111a24;
  --line:#243040; --line-soft:#1b2532; --soft:#0f1722; --blue-10:#0f161f;
  --g50:#0d141d; --g100:#151e2a; --g200:#243040; --g300:#33414f; --g400:#7b8797;
  --g500:#95a1b2; --g600:#b3bdcb; --g700:#cfd7e3; --g800:#e6ecf4; --g900:#f4f7fb;
  --brand-50:#10202f; --brand-100:#12283c; --brand-200:#1a3a55;
}
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{font-family:"Inter","Inter Variable",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;
  background:var(--bg);color:var(--text);line-height:1.5;font-size:15px;-webkit-font-smoothing:antialiased}
a{color:var(--brand-600);text-decoration:none}
img,svg{max-width:100%}
.container{width:100%;max-width:1120px;margin:0 auto;padding:0 24px}
@media (max-width:640px){.container{padding:0 12px}}

/* ---------------- header ---------------- */
.site-header{position:sticky;top:0;z-index:100;background:var(--bg);border-bottom:1px solid var(--line)}
.header-inner{display:flex;align-items:center;height:64px;gap:8px}
.logo{display:inline-flex;align-items:center;flex-shrink:0}
.logo svg{height:30px;width:auto;display:block}
.main-nav{display:none;align-items:center;gap:4px;margin-left:32px}
@media (min-width:1150px){.main-nav{display:flex}}
.nav-link{display:flex;align-items:center;height:36px;padding:0 16px;border-radius:8px;
  font-size:14px;font-weight:500;color:var(--g700);transition:.2s}
.nav-link:hover{background:var(--g50);color:var(--g700)}
.nav-link.active{color:var(--brand-600)}
.header-spacer{flex:1}
.icon-btn{display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;
  border:none;background:transparent;border-radius:8px;cursor:pointer;color:var(--g700);font-size:17px}
.icon-btn:hover{background:var(--g50)}
.lang-select{height:40px;border:none;border-radius:8px;background:var(--g100);color:var(--g800);
  font-size:14px;font-weight:500;padding:0 12px;min-width:120px;cursor:pointer;font-family:inherit}
.header-auth{display:none;align-items:center;gap:8px;margin-left:8px}
@media (min-width:1150px){.header-auth{display:flex}}
.balance-pill{display:inline-flex;align-items:center;height:36px;padding:0 14px;border-radius:8px;
  background:var(--brand-50);color:var(--brand-700);font-weight:700;font-size:14px}
.mobile-only{display:flex}
@media (min-width:1150px){.mobile-only{display:none}}
.mobile-menu{display:none;background:var(--bg);border-bottom:1px solid var(--line);padding:8px 12px 12px}
.mobile-menu.open{display:block}
.mobile-menu a{display:block;padding:10px 12px;border-radius:8px;color:var(--g700);font-size:15px}
.mobile-menu a:hover{background:var(--g50)}
@media (min-width:1150px){.mobile-menu{display:none!important}}

/* ---------------- buttons ---------------- */
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;height:40px;padding:0 16px;
  border-radius:8px;font-size:15px;font-weight:500;font-family:inherit;border:1px solid transparent;
  cursor:pointer;transition:all .2s cubic-bezier(.645,.045,.355,1);white-space:nowrap;text-align:center;line-height:1.2}
.btn:hover{text-decoration:none}
.btn-primary{background:var(--brand-600);color:#fff}
.btn-primary:hover{background:var(--brand-700)}
.btn-outline{background:transparent;border-color:var(--brand-600);color:var(--brand-600)}
.btn-outline:hover{background:var(--brand-50);border-color:var(--brand-700);color:var(--brand-700)}
.btn-ghost{background:transparent;color:var(--g700)}
.btn-ghost:hover{background:var(--g50)}
.btn-lg{height:40px;padding:0 24px;font-size:17px}
.btn-sm{height:32px;padding:0 12px;font-size:13.5px}
.btn-block{width:100%}
.btn[disabled]{opacity:.5;cursor:not-allowed}

/* ---------------- flash ---------------- */
.flash-wrap{margin-top:16px}
.flash{padding:12px 16px;border-radius:10px;font-size:14.5px;margin-bottom:8px;border:1px solid}
.flash.ok{background:#ecfdf5;border-color:#a7f3d0;color:#065f46}
.flash.error{background:#fef2f2;border-color:#fecaca;color:#991b1b}

/* ---------------- hero ---------------- */
.hero{background:linear-gradient(180deg,#fff 0%,var(--brand-50) 100%);overflow:hidden;position:relative}
html[data-theme="dark"] .hero{background:linear-gradient(180deg,#0a0d12 0%,#0e1a28 100%)}
.hero-inner{position:relative;z-index:10;padding-top:56px}
.hero-grid{display:grid;grid-template-columns:1fr;gap:32px;align-items:start}
@media (min-width:1280px){
  .hero-grid{grid-template-columns:640px 384px;gap:80px}
  .hero-inner{padding-left:0;padding-right:0}
}
.hero-copy h1{margin:0 0 16px;font-weight:600;color:var(--g700);
  font-size:32px;line-height:40px;letter-spacing:-.5px}
.hero-copy h1 .brand{color:var(--brand-600)}
@media (min-width:640px){.hero-copy h1{font-size:38px;line-height:46px}}
@media (min-width:1024px){.hero-copy h1{font-size:44px;line-height:52px}}
@media (min-width:1280px){.hero-copy h1{font-size:48px;line-height:56px;font-weight:700}}
.hero-lead{font-size:17px;line-height:27px;color:var(--g500);margin:0 0 40px;max-width:640px}
.hero-actions{display:flex;flex-direction:column;gap:16px}
@media (min-width:640px){.hero-actions{flex-direction:row;align-items:center}}
.hero-actions .btn{width:100%}
@media (min-width:640px){.hero-actions .btn{width:auto}}

.hero-visual{display:none;position:relative;width:384px;height:384px;border-radius:16px;
  background:var(--brand-50);padding:40px 32px 12px;pointer-events:none;overflow:hidden}
@media (min-width:1280px){.hero-visual{display:block}}
html[data-theme="dark"] .hero-visual{background:#0f1c2b}
.hero-visual-mask{position:relative;height:100%;overflow:hidden}
.hero-track{display:flex;flex-direction:column;animation:heroScroll 38s linear infinite}
@keyframes heroScroll{from{transform:translateY(0)}to{transform:translateY(-50%)}}
.hero-sms{display:flex;align-items:flex-start;gap:14px;width:100%;max-width:316px;min-height:57px;
  margin:0 auto 16px;padding:10px 16px;border-radius:17px;border:1px solid var(--g200);
  background:var(--card);box-shadow:var(--shadow-md)}
.hero-sms-ico{flex:0 0 28px;width:28px;height:28px;border-radius:6px;display:grid;place-items:center;
  background:var(--brand-50);font-size:15px}
.hero-sms-name{font-size:11px;line-height:11px;font-weight:700;color:var(--g900);margin-bottom:6px}
.hero-sms-text{font-size:11px;line-height:16px;color:var(--g700)}

.hero-stats{display:grid;grid-template-columns:repeat(2,1fr);gap:24px;padding:48px 0 40px;text-align:center}
@media (min-width:768px){.hero-stats{grid-template-columns:repeat(4,1fr)}}
.stat b{display:block;font-size:24px;line-height:30px;font-weight:800;color:var(--brand-600);margin-bottom:6px}
.stat span{font-size:13px;line-height:16px;color:var(--g500)}

/* ---------------- generic sections ---------------- */
.section{padding:56px 0}
.section.white{background:var(--bg)}
.section.soft{background:var(--brand-50)}
.section.grad{background:linear-gradient(180deg,var(--brand-50) 0%,var(--bg) 100%)}
h2.sec-title{margin:0 auto 16px;max-width:620px;text-align:center;font-size:22px;line-height:32px;
  font-weight:600;color:var(--g700)}
@media (min-width:1024px){h2.sec-title{font-size:32px;line-height:40px}}
p.sec-sub{margin:0 auto 32px;max-width:640px;text-align:center;font-size:15px;line-height:22px;color:var(--g500)}
@media (min-width:640px){p.sec-sub{margin-bottom:44px}}

/* steps */
.steps{display:grid;grid-template-columns:1fr;gap:16px;max-width:1104px;margin:0 auto}
@media (min-width:768px){.steps{grid-template-columns:1fr 1fr}}
@media (min-width:1024px){.steps{grid-template-columns:repeat(3,1fr);gap:48px}}
.step{display:flex;width:100%;max-width:336px;margin:0 auto;border-radius:16px;background:var(--blue-10);
  padding:32px}
@media (min-width:1024px){.step{min-height:250px}}
.step-inner{display:flex;flex-direction:column;gap:28px}
.step-ico{display:flex;height:48px;width:48px;align-items:center;justify-content:center;border-radius:12px;
  background:var(--brand-100);color:var(--brand-500);font-size:20px}
.step h3{margin:0 0 8px;font-size:20px;line-height:24px;font-weight:600;color:var(--g700)}
.step p{margin:0;font-size:15px;line-height:20px;color:var(--g500)}

/* ---------------- free numbers widget ---------------- */
.fw-wrap{position:relative;max-width:1120px;margin:0 auto;border:1px solid var(--line);border-radius:8px;
  background:var(--card);box-shadow:var(--shadow-sm);overflow:hidden;height:560px;display:grid;
  grid-template-columns:300px 1fr 1.1fr}
@media (max-width:1000px){.fw-wrap{grid-template-columns:1fr;height:auto;max-height:none}}
.fw-tip{position:absolute;left:312px;top:116px;z-index:6;display:none;align-items:center;gap:8px;
  padding:8px 20px 8px 24px;border-radius:12px;background:var(--brand-600);color:#fff;font-size:14px;line-height:20px;
  box-shadow:0 10px 15px -3px rgba(24,144,255,.35)}
.fw-tip:before{content:"";position:absolute;right:100%;top:50%;transform:translateY(-50%);
  border:7px solid transparent;border-right-color:var(--brand-600)}
@media (min-width:1024px){.fw-tip{display:flex}}
@media (max-width:1000px){.fw-tip{display:none}}
.fw-col{min-height:0;display:flex;flex-direction:column;overflow:hidden}
.fw-col + .fw-col{border-left:1px solid var(--line-soft)}
@media (max-width:1000px){
  .fw-col + .fw-col{border-left:none;border-top:1px solid var(--line-soft)}
  .fw-col{max-height:360px}
}
.fw-search{padding:16px 12px 10px;flex-shrink:0}
.fw-search input{width:100%;padding:9px 14px;border:1px solid var(--g300);border-radius:8px;font-size:15px;
  font-family:inherit;background:var(--card);color:var(--text);outline:none}
.fw-search input:focus{border-color:var(--brand-600)}
.fw-list{flex:1;min-height:0;overflow-y:auto;padding:4px 10px 20px}
.fw-country{display:flex;align-items:center;gap:12px;min-height:40px;padding:9px 14px;border-radius:8px;
  color:var(--g800);font-size:15px;cursor:pointer;border:none;background:transparent;width:100%;text-align:left;
  font-family:inherit}
.fw-country:hover{background:var(--g100)}
.fw-country.active{background:var(--brand-50);color:var(--brand-700)}
.fw-country .flag{font-size:18px;flex:0 0 auto}
.fw-country .cname{flex:1;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.fw-country .dial{font-size:12px;color:var(--g400)}
.fw-col-label{padding:6px 16px;font-size:12px;font-weight:500;text-transform:uppercase;letter-spacing:.4px;color:var(--g400);flex-shrink:0}
.fw-num{display:flex;align-items:center;justify-content:space-between;gap:8px;min-height:44px;padding:10px 14px;
  border-radius:8px;cursor:pointer;border:none;background:transparent;width:100%;text-align:left;font-family:inherit}
.fw-num:hover{background:var(--g100)}
.fw-num.active{background:var(--brand-50)}
.fw-num .num{font-size:15px;font-weight:600;color:var(--g800)}
.fw-num .svc{font-size:10.5px;font-weight:700;text-transform:uppercase;letter-spacing:.5px;
  padding:2px 8px;border-radius:999px;border:1px solid var(--line-soft);color:var(--g400)}
.fw-num .svc.old{color:var(--g400)}
.fw-num .svc.live{color:var(--green-500);border-color:var(--green-100)}
.fw-num .svc.new{color:var(--brand-600);border-color:var(--brand-200);background:var(--brand-50)}
.fw-messages{padding:6px 16px 16px;overflow-y:auto}
.fw-msg{border:1px solid var(--line-soft);border-radius:12px;padding:12px 14px;margin-bottom:10px;background:var(--card)}
.fw-msg .sender{font-size:11px;font-weight:700;letter-spacing:.4px;text-transform:uppercase;color:var(--brand-600)}
.fw-msg .text{font-size:14px;margin-top:4px;color:var(--g800);word-break:break-word}
.fw-msg .when{font-size:12px;color:var(--g400);margin-top:6px}
.fw-empty{padding:28px 10px;text-align:center;color:var(--g400);font-size:14px}
.fw-svcbar{grid-column:1/-1;display:flex;align-items:center;gap:10px;padding:10px 16px;
  border-bottom:1px solid var(--line-soft);flex-wrap:wrap}
.fw-svc-label{font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:.4px;color:var(--g400)}
.fw-svcbar .input{max-width:360px;height:38px}
.fw-svc-note{font-size:12.5px;color:var(--g400)}
.fw-col-label{display:flex;align-items:center;gap:8px}
.fw-gen{margin-left:auto;height:26px;padding:0 10px;border-radius:999px;border:1px solid var(--brand-600);
  background:transparent;color:var(--brand-600);font-size:12px;font-weight:600;cursor:pointer;font-family:inherit}
.fw-gen:hover{background:var(--brand-50)}
.fw-live{margin-left:auto;font-size:11px;font-weight:600;color:var(--green-500);letter-spacing:0;text-transform:none}
.fw-country .dial{white-space:nowrap}

/* home country cards (free numbers) */
.cty-head{display:flex;align-items:center;justify-content:center;gap:10px;flex-wrap:wrap;margin:-8px 0 20px}
.cty-head-svc{display:inline-flex;align-items:center;gap:6px;padding:5px 14px;border-radius:999px;
  background:var(--brand-50);border:1px solid var(--brand-200);color:var(--brand-700);font-weight:700;font-size:13.5px}
.cty-head-note{font-size:13px;color:var(--g500)}
.cty-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:16px}
.cty-card{display:flex;flex-direction:column;align-items:center;text-align:center;gap:4px;
  background:var(--card);border:1px solid var(--line-soft);border-radius:16px;padding:24px 14px 20px;
  box-shadow:var(--shadow-sm);transition:.15s;color:inherit}
.cty-card:hover{border-color:var(--brand-300);box-shadow:0 10px 26px rgba(24,144,255,.12);transform:translateY(-2px)}
.cty-card.busy{opacity:.65;pointer-events:none}
.cty-flag{display:flex;align-items:center;justify-content:center;width:58px;height:58px;border-radius:50%;
  background:var(--soft);border:1px solid var(--line-soft);font-size:30px;line-height:1;margin-bottom:6px}
.cty-name{font-weight:700;font-size:15px;color:var(--g800)}
.cty-count{font-size:13px;color:var(--g400)}
.cty-open{font-size:13.5px;font-weight:600;color:var(--brand-600);margin-top:2px}

/* social block */
.social-block{margin:56px auto 0;max-width:620px;text-align:center}
.social-block h3{margin:0 0 20px;font-size:20px;font-weight:600;color:var(--g700)}
.social-row{display:flex;justify-content:center;gap:12px;flex-wrap:wrap}
.social-btn{display:inline-flex;align-items:center;justify-content:center;width:46px;height:46px;border-radius:50%;
  border:1px solid var(--line-soft);background:var(--card);font-size:20px;transition:.2s}
.social-btn:hover{box-shadow:0 4px 24px rgba(24,144,255,.12);transform:translateY(-1px)}
.social-note{margin:20px auto 0;max-width:420px;font-size:15px;line-height:20px;color:var(--g500)}

/* ---------------- tariffs ---------------- */
.tariff-head{text-align:center}
.tariff-sub{margin:16px 0 0;font-size:17px;color:var(--g900)}
.tariff-select-row{display:flex;justify-content:center;margin:24px 0 40px}
.country-select{display:flex;align-items:center;gap:8px;height:40px;padding:0 14px;border-radius:10px;
  border:1px solid var(--g300);background:var(--card);cursor:pointer;font-family:inherit;min-width:190px}
.country-select span:first-child{color:var(--brand-600);font-size:15px}
.country-select .lbl{flex:1;text-align:left;font-size:17px;color:var(--brand-600)}
.country-select:hover{border-color:var(--brand-600)}
.tariff-grid{display:flex;flex-direction:column;gap:24px;max-width:930px;margin:0 auto}
@media (min-width:1024px){.tariff-grid{flex-direction:row}}
.tariff-card{flex:1;min-width:0;display:flex;flex-direction:column;gap:16px;background:var(--card);
  border:1px solid var(--line);border-radius:16px;padding:33px 25px;text-align:left}
.tariff-tag{align-self:flex-start;display:inline-flex;align-items:center;height:24px;padding:0 8px;border-radius:4px;
  background:var(--brand-50);color:var(--brand-600);font-size:13px;line-height:1}
.tariff-card h3{margin:0;font-size:19px;font-weight:700;line-height:1.25;color:var(--g800)}
.tariff-desc{margin:-8px 0 0;font-size:15px;line-height:1.35;color:var(--g500)}
.tariff-price-box{display:flex;align-items:baseline;gap:8px;justify-content:center;padding:16px 24px;border-radius:8px;
  background:var(--blue-10);min-height:72px}
.tariff-price{font-size:26px;font-weight:800;color:var(--g900)}
.tariff-price-label{font-size:13px;color:var(--g500)}
.check-list{list-style:none;margin:8px 0 0;padding:0;display:flex;flex-direction:column;gap:8px}
.check-list li{display:flex;align-items:center;gap:12px;font-size:15px;line-height:1.35;color:var(--g800)}
.check-list .tick{flex:0 0 24px;display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;
  border-radius:8px;background:var(--green-100);color:var(--green-500);font-size:12px;font-weight:700}
.tariff-card .btn{margin-top:auto}

/* ---------------- FAQ ---------------- */
.faq-list{display:flex;flex-direction:column;gap:12px;max-width:1104px;margin:0 auto}
.faq-item{background:var(--card);border:1px solid var(--line-soft);border-radius:16px;padding:16px 24px;
  box-shadow:var(--shadow-sm);transition:.3s;cursor:pointer}
.faq-item:hover{box-shadow:0 4px 6px -1px rgba(16,24,40,.1);border-color:var(--line)}
.faq-q{display:flex;align-items:center;justify-content:space-between;gap:16px;font-size:15px;line-height:1.35;
  color:var(--g700);user-select:none}
@media (min-width:640px){.faq-q{font-size:16px}}
.faq-plus{position:relative;flex:0 0 13px;width:13px;height:13px;display:inline-flex;align-items:center;justify-content:center}
.faq-plus:before,.faq-plus:after{content:"";position:absolute;width:13px;height:2px;border-radius:99px;background:var(--g900)}
.faq-plus:after{transform:rotate(90deg);transition:transform .25s}
.faq-item.open .faq-plus:after{transform:rotate(0deg)}
.faq-a{display:none;margin-top:12px;font-size:14px;line-height:24px;color:var(--g500)}
.faq-item.open .faq-a{display:block}

/* ---------------- footer ---------------- */
.site-footer{background:var(--brand-900);color:rgba(255,255,255,.7);margin-top:0}
.footer-inner{max-width:1104px;margin:0 auto;padding:40px 24px 24px}
.footer-top{display:flex;flex-wrap:wrap;gap:32px}
.footer-brand{width:100%;flex-shrink:0}
@media (min-width:1024px){.footer-brand{width:232px;margin-right:60px}}
.footer-brand svg{height:30px;width:auto;display:block;margin-bottom:16px}
.footer-brand p{margin:0 0 24px;font-size:15px;line-height:20px;color:rgba(255,255,255,.7)}
.footer-social{display:flex;gap:22px}
.footer-social a{display:inline-flex;align-items:center;justify-content:center;width:30px;height:30px;border-radius:10px;
  background:rgba(255,255,255,.1);transition:.3s;color:#fff;font-size:14px}
.footer-social a:hover{background:rgba(255,255,255,.2)}
.footer-cols{flex:1;display:grid;grid-template-columns:1fr;gap:24px}
@media (min-width:768px){.footer-cols{grid-template-columns:repeat(3,1fr)}}
.footer-cols h5{margin:0 0 14px;font-size:14px;font-weight:600;color:#fff}
.footer-cols ul{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:10px}
.footer-cols a{color:rgba(255,255,255,.7);font-size:14px;line-height:20px;transition:.2s}
.footer-cols a:hover{color:#fff}
.footer-bottom{border-top:1px solid rgba(255,255,255,.14);margin-top:32px;padding-top:18px;display:flex;
  justify-content:space-between;gap:12px;flex-wrap:wrap;font-size:13px;color:rgba(255,255,255,.5)}
.footer-bottom a{color:rgba(255,255,255,.6)}

/* ---------------- generic page bits ---------------- */
.page-head{padding:32px 0 8px}
.page-head h1{margin:0 0 8px;font-size:30px;line-height:38px;font-weight:600;color:var(--g700)}
.page-head p{margin:0;color:var(--g500);font-size:15px}
.page-body{padding:16px 0 56px}
.panel{background:var(--card);border:1px solid var(--line-soft);border-radius:16px;padding:24px;
  box-shadow:var(--shadow-sm)}
.panel h3{margin:0 0 10px;font-size:18px;font-weight:600;color:var(--g700)}
.panel p{margin:0;color:var(--g500);font-size:14.5px}
.grid-2{display:grid;grid-template-columns:1fr;gap:16px}
.grid-3{display:grid;grid-template-columns:1fr;gap:16px}
@media (min-width:768px){.grid-2{grid-template-columns:1fr 1fr}.grid-3{grid-template-columns:repeat(3,1fr)}}
.field-row{display:flex;gap:12px;flex-wrap:wrap}
.field{display:flex;flex-direction:column;gap:6px;margin-bottom:14px}
.field label{font-size:13px;font-weight:600;color:var(--g500)}
.input,select.input{width:100%;height:42px;padding:0 14px;border:1px solid var(--g300);border-radius:8px;
  font-size:15px;font-family:inherit;background:var(--card);color:var(--text);outline:none}
.input:focus{border-color:var(--brand-600);box-shadow:0 0 0 3px rgba(24,144,255,.14)}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0 20px}
.chip{display:inline-flex;align-items:center;gap:6px;height:36px;padding:0 14px;border-radius:999px;
  border:1px solid var(--line);background:var(--card);color:var(--g700);font-size:14px;font-weight:500}
.chip:hover{border-color:var(--brand-600);color:var(--brand-600)}
.chip.active{background:var(--brand-600);border-color:var(--brand-600);color:#fff}
.country-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px}
.ccard{background:var(--card);border:1px solid var(--line-soft);border-radius:14px;padding:16px;display:flex;
  flex-direction:column;gap:10px;box-shadow:var(--shadow-sm);transition:.15s}
.ccard:hover{border-color:var(--brand-300);box-shadow:0 8px 24px rgba(24,144,255,.08)}
.cc-top{display:flex;align-items:center;gap:10px}
.cc-flag{font-size:22px;line-height:1}
.cc-name{font-weight:700;font-size:15px;color:var(--g800)}
.cc-meta{font-size:12.5px;color:var(--g400)}
.cc-price{font-size:19px;font-weight:800;color:var(--brand-600)}
.cc-price small{font-size:12px;font-weight:500;color:var(--g400)}
.cc-actions{display:flex;gap:8px;margin-top:4px}
.cc-actions .btn{flex:1}
.cc-actions form{flex:1;display:flex}
.cc-actions form .btn{width:100%}
.table-wrap{overflow-x:auto;border:1px solid var(--line-soft);border-radius:14px;background:var(--card)}
table{width:100%;border-collapse:collapse;font-size:14.5px}
th,td{padding:12px 16px;text-align:left;border-bottom:1px solid var(--line-soft);white-space:nowrap}
th{background:var(--soft);font-size:12px;text-transform:uppercase;letter-spacing:.4px;color:var(--g500);font-weight:600}
tr:last-child td{border-bottom:none}
td.num{font-variant-numeric:tabular-nums}
.price-cell{font-weight:700;color:var(--brand-600)}
.badge{display:inline-block;padding:3px 10px;border-radius:999px;font-size:12px;font-weight:700}
.badge.active{background:#ecfdf5;color:#065f46}
.badge.expired{background:var(--g100);color:var(--g500)}
.badge.canceled{background:#fef2f2;color:#991b1b}
.cc-badge{display:inline-block;margin-left:6px;padding:1px 8px;border-radius:999px;background:var(--brand-50);
  color:var(--brand-700);font-size:11.5px;font-weight:700;vertical-align:middle}
.cc-range{height:34px;margin-bottom:8px;font-size:13px;padding:0 8px}
.admin-form{display:inline-flex;gap:6px;align-items:center;flex-wrap:wrap}
.admin-form .input{height:32px;font-size:13px;padding:0 8px}
.admin-table td{vertical-align:middle}
.admin-table form{display:inline-flex;gap:6px;align-items:center}
.admin-tabs{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 18px}
.admin-tabs .chip{height:34px}
.admin-note{font-size:13px;color:var(--g400)}

/* receive */
.recv-tags{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}
.recv-tag{display:inline-flex;align-items:center;gap:6px;padding:5px 12px;border-radius:999px;
  font-size:12.5px;font-weight:700;border:1px solid var(--brand-200);background:var(--brand-50);color:var(--brand-700)}
.recv-tag.green{border-color:var(--green-100);background:#f0fdf4;color:#15803d}
html[data-theme="dark"] .recv-tag.green{background:#0d2317;border-color:#14532d;color:#4ade80}
.timer-label{color:#dc2626;font-weight:600;white-space:nowrap}
.timer-label .timer-val{color:#dc2626}
.recv-grid{display:grid;grid-template-columns:1fr;gap:18px}
@media (min-width:1024px){.recv-grid{grid-template-columns:1.15fr .85fr}}
.phone-row{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.phone{font-size:32px;font-weight:800;letter-spacing:.5px;font-variant-numeric:tabular-nums;color:var(--g900)}
.timer-row{display:flex;align-items:center;gap:12px;margin-top:16px;font-size:14px;color:var(--g500)}
.timer-val{font-weight:800;color:var(--g900);font-variant-numeric:tabular-nums;font-size:16px}
.bar{height:8px;border-radius:999px;background:var(--brand-100);overflow:hidden;flex:1}
.bar i{display:block;height:100%;width:100%;background:linear-gradient(90deg,var(--brand-600),var(--brand-400));
  border-radius:999px;transition:width .9s linear}
.msgs{display:flex;flex-direction:column;gap:10px;margin-top:6px}
.msg{border:1px solid var(--line-soft);border-radius:12px;padding:12px 14px;background:var(--soft)}
.msg .sender{font-size:11px;font-weight:700;color:var(--brand-600);text-transform:uppercase;letter-spacing:.4px}
.msg .text{font-size:15px;margin-top:4px;word-break:break-word;color:var(--g800)}
.empty{padding:26px;text-align:center;color:var(--g400);border:1px dashed var(--line);border-radius:12px;font-size:14px}
.recv-actions{display:flex;gap:10px;margin-top:16px;flex-wrap:wrap}

/* auth */
.auth-card{max-width:420px;margin:40px auto 64px;background:var(--card);border:1px solid var(--line-soft);
  border-radius:16px;padding:28px;box-shadow:var(--shadow-sm)}
.auth-card h1{margin:0 0 6px;font-size:24px;font-weight:600;color:var(--g700)}
.auth-card p.sub{margin:0 0 20px;color:var(--g500);font-size:14.5px}
.auth-foot{font-size:14px;color:var(--g500);margin-top:16px;text-align:center}
.kv{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin-bottom:20px}
.kv .panel b{display:block;font-size:24px;font-weight:800;color:var(--g900)}
.kv .panel span{font-size:13px;color:var(--g500)}

/* docs */
pre{background:#0b1220;color:#e2e8f0;border-radius:12px;padding:16px;overflow:auto;font-size:13px;line-height:1.55}
code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
.doc-sec{background:var(--card);border:1px solid var(--line-soft);border-radius:14px;padding:22px;margin-bottom:16px;
  box-shadow:var(--shadow-sm)}
.doc-sec h3{margin:0 0 8px;font-size:17px;color:var(--g700)}
.doc-sec p{color:var(--g500);margin:0 0 12px;font-size:14.5px}
.endpoint{display:inline-block;font-weight:700;padding:3px 9px;border-radius:7px;font-size:12.5px;margin-right:8px}
.endpoint.get{background:#e0f2fe;color:#0369a1}
.endpoint.post{background:#dcfce7;color:#166534}
.review-card{background:var(--card);border:1px solid var(--line-soft);border-radius:16px;padding:20px;
  box-shadow:var(--shadow-sm)}
.review-stars{color:#fbbf24;font-size:15px;letter-spacing:2px}
.review-card p{margin:10px 0 14px;font-size:14.5px;color:var(--g700)}
.review-who{font-size:13px;color:var(--g500)}
"""

# --------------------------------------------------------------------------- #
#  JS
# --------------------------------------------------------------------------- #

JS = r"""
(function(){
  try{
    if(localStorage.getItem('on-theme')==='dark'){ document.documentElement.dataset.theme='dark'; }
  }catch(e){}
})();

function toggleMenu(){
  var m = document.getElementById('mobileMenu');
  if (m) m.classList.toggle('open');
}

function toggleTheme(){
  var root=document.documentElement;
  var dark = root.dataset.theme!=='dark';
  if(dark){ root.dataset.theme='dark'; } else { root.removeAttribute('data-theme'); }
  try{ localStorage.setItem('on-theme', dark?'dark':'light'); }catch(e){}
}

function copyText(text, btn){
  var done = function(){
    var old = btn.textContent;
    btn.textContent = 'Copied!';
    setTimeout(function(){ btn.textContent = old; }, 1400);
  };
  if (navigator.clipboard && navigator.clipboard.writeText){
    navigator.clipboard.writeText(text).then(done).catch(function(){ fallbackCopy(text, done); });
  } else { fallbackCopy(text, done); }
}

function fallbackCopy(text, cb){
  var ta = document.createElement('textarea');
  ta.value = text; ta.style.position='fixed'; ta.style.opacity='0';
  document.body.appendChild(ta); ta.select();
  try { document.execCommand('copy'); } catch(e){}
  document.body.removeChild(ta); cb();
}

function pad2(n){ return n<10 ? '0'+n : ''+n; }

function fmtTime(sec){
  sec = Math.max(0, Math.floor(sec));
  var m = Math.floor(sec/60), s = sec%60;
  return pad2(m)+':'+pad2(s);
}

document.addEventListener('click', function(e){
  var it = e.target.closest ? e.target.closest('.faq-item') : null;
  if (it && e.target.closest('.faq-q')) it.classList.toggle('open');
});

// -------- free numbers widget (live) --------
function initFreeWidget(cfg){
  var wrap = document.getElementById('fwWrap');
  var svcEl = document.getElementById('fwService');
  var cEl = document.getElementById('fwCountries');
  var nEl = document.getElementById('fwNumbers');
  var mEl = document.getElementById('fwMessages');
  var sEl = document.getElementById('fwSearch');
  var gEl = document.getElementById('fwGen');
  var noteEl = document.getElementById('fwSvcNote');
  if (!wrap || !cEl || !nEl || !mEl) return;

  var state = {
    service: (cfg && cfg.service && cfg.service.slug) || '',
    country: (cfg && cfg.country && cfg.country.code) || '',
    number: (cfg && cfg.number) || ''
  };
  var data = cfg || {};
  var svcSig = '';

  function esc(s){
    return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  }

  function fetchWidget(fresh){
    var params = ['service=' + encodeURIComponent(state.service),
                  'country=' + encodeURIComponent(state.country)];
    if (state.number) params.push('number=' + encodeURIComponent(state.number));
    if (fresh) params.push('fresh=1');
    return fetch('/api/widget?' + params.join('&')).then(function(r){ return r.json(); }).then(function(d){
      if (!d || !d.ok) return;
      data = d;
      if (d.service) state.service = d.service.slug;
      if (d.country) state.country = d.country.code;
      state.number = d.number || '';
      renderServices();
      renderCountries();
      renderNumbers();
      renderMessages();
    }).catch(function(){});
  }

  function renderServices(){
    if (!svcEl) return;
    var list = data.services || [];
    var sig = list.map(function(s){ return s.slug + ':' + s.range_count; }).join('|') + '#' + state.service;
    if (sig !== svcSig){
      svcSig = sig;
      svcEl.innerHTML = list.map(function(s){
        return '<option value="' + esc(s.slug) + '"' + (s.slug === state.service ? ' selected' : '') + '>' +
          esc(s.name) + ' — ' + s.range_count + ' ranges</option>';
      }).join('');
    }
    if (noteEl && data.service){
      noteEl.textContent = 'Countries with the most ranges for ' + data.service.name + ' come first.';
    }
  }

  function renderCountries(){
    var q = ((sEl && sEl.value) || '').trim().toLowerCase();
    var list = (data.countries || []).filter(function(c){
      return !q || c.name.toLowerCase().indexOf(q) >= 0 || String(c.dial).indexOf(q) >= 0;
    });
    if (!list.length){
      cEl.innerHTML = '<div class="fw-empty">No countries for this service</div>';
      return;
    }
    cEl.innerHTML = list.map(function(c){
      return '<button type="button" class="fw-country' + (c.code === state.country ? ' active' : '') +
        '" data-code="' + esc(c.code) + '">' +
        '<span class="flag">' + c.flag + '</span>' +
        '<span class="cname">' + esc(c.name) + '</span>' +
        '<span class="dial">' + esc(c.dial) + ' · ' + c.count + '</span></button>';
    }).join('');
    cEl.querySelectorAll('.fw-country').forEach(function(b){
      b.addEventListener('click', function(){
        state.country = b.dataset.code;
        state.number = '';
        cEl.querySelectorAll('.fw-country').forEach(function(x){ x.classList.remove('active'); });
        b.classList.add('active');
        fetchWidget(false);
      });
    });
  }

  function renderNumbers(){
    var list = data.numbers || [];
    if (!list.length){
      nEl.innerHTML = '<div class="fw-empty">No free numbers right now</div>';
      return;
    }
    nEl.innerHTML = list.map(function(n){
      var tag = n.kind === 'live' ? 'live' : (n.kind === 'new' ? 'new' : 'old');
      return '<button type="button" class="fw-num' + (n.number === state.number ? ' active' : '') +
        '" data-num="' + esc(n.number) + '">' +
        '<span class="num">' + esc(n.number) + '</span>' +
        '<span class="svc ' + tag + '">' + tag + '</span></button>';
    }).join('');
    nEl.querySelectorAll('.fw-num').forEach(function(b){
      b.addEventListener('click', function(){
        state.number = b.dataset.num;
        nEl.querySelectorAll('.fw-num').forEach(function(x){ x.classList.remove('active'); });
        b.classList.add('active');
        renderMessages();
      });
    });
  }

  function renderMessages(){
    var num = (data.numbers || []).filter(function(n){ return n.number === state.number; })[0];
    if (!num){
      mEl.innerHTML = '<div class="fw-empty">Pick a number to see messages</div>';
      return;
    }
    if (!num.msgs || !num.msgs.length){
      mEl.innerHTML = '<div class="fw-empty">' + (num.kind === 'old'
        ? 'Old demo number — press Generate for a fresh one'
        : 'Waiting for a live message on ' + esc(num.number) + '…') + '</div>';
      return;
    }
    mEl.innerHTML = num.msgs.map(function(m){
      return '<div class="fw-msg"><div class="sender">' + esc(m.sender) + '</div>' +
        '<div class="text">' + esc(m.text) + '</div>' +
        '<div class="when">' + esc(m.when) + '</div></div>';
    }).join('');
  }

  if (svcEl) svcEl.addEventListener('change', function(){
    state.service = svcEl.value;
    state.country = '';
    state.number = '';
    fetchWidget(false);
  });
  if (sEl) sEl.addEventListener('input', function(){ renderCountries(); });
  if (gEl) gEl.addEventListener('click', function(){
    if (gEl.disabled) return;
    gEl.disabled = true;
    var oldLabel = gEl.textContent;
    gEl.textContent = 'Generating…';
    fetch('/api/widget/generate', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({service: state.service, country: state.country})
    }).then(function(r){ return r.json(); }).then(function(d){
      if (d && d.ok && d.number){
        state.number = d.number;
        return fetchWidget(false);
      }
      nEl.innerHTML = '<div class="fw-empty">' + esc((d && d.error) || 'Could not generate a number right now') + '</div>';
    }).catch(function(){
      nEl.innerHTML = '<div class="fw-empty">Could not generate a number right now</div>';
    }).then(function(){
      gEl.disabled = false;
      gEl.textContent = oldLabel;
    });
  });

  renderServices();
  renderCountries();
  renderNumbers();
  renderMessages();
  setInterval(function(){ if (!document.hidden) fetchWidget(false); }, 6000);
}
"""

LOGO = r"""<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 146 30"><rect x="0.5" y="2" width="23" height="26" rx="7" fill="#1890ff"/><rect x="6" y="6" width="12" height="14" rx="2.2" fill="#fff"/><circle cx="12" cy="23.6" r="1.7" fill="#fff"/><text x="30" y="22" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="19" font-weight="800" fill="#1890ff" letter-spacing="-0.3">OnlineSMS</text></svg>"""

BASE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }} — OnlineSMS</title>
<meta name="description" content="Temporary virtual phone numbers to receive SMS codes online.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<style>{{ css|safe }}</style>
<script>{{ js|safe }}</script>
</head>
<body>
<header class="site-header">
  <div class="container header-inner">
    <a class="logo" href="/" aria-label="Main page">{{ logo|safe }}</a>
    <nav class="main-nav" aria-label="Main navigation">
      <a href="/" class="nav-link {{ 'active' if active == '/' else '' }}">Receive SMS</a>
      <a href="/#price" class="nav-link">Pricing</a>
      <a href="/reviews" class="nav-link {{ 'active' if active.startswith('/reviews') else '' }}">Reviews</a>
    </nav>
    <div class="header-spacer"></div>
    <button type="button" class="icon-btn" id="themeBtn" aria-label="Theme" onclick="toggleTheme()">◐</button>
    <select class="lang-select" aria-label="Language" onchange="this.selectedIndex=0">
      <option value="en" selected>English</option>
      <option value="ar">العربية</option>
      <option value="de">Deutsch</option>
      <option value="es">Español</option>
      <option value="fr">Français</option>
      <option value="hi">हिन्दी</option>
      <option value="nl">Nederlands</option>
      <option value="pl">Polski</option>
      <option value="pt">Português</option>
      <option value="ru">Русский</option>
      <option value="zh">简体中文</option>
    </select>
    <div class="header-auth">
    {% if user %}
      <a class="balance-pill" href="/profile">${{ '%.2f'|format(user['balance']) }}</a>
      <a class="btn btn-ghost btn-sm" href="/profile">{{ user['username'] }}</a>
      <a class="btn btn-outline btn-sm" href="/logout">Log out</a>
    {% else %}
      <a class="nav-link" href="/login">Sign in</a>
      <a class="btn btn-primary" href="/register">Get access</a>
    {% endif %}
    </div>
    <button type="button" class="icon-btn mobile-only" id="menuBtn" aria-label="Menu" onclick="toggleMenu()">☰</button>
  </div>
</header>
<div class="mobile-menu" id="mobileMenu">
  <a href="/">Receive SMS</a>
  <a href="/#price">Pricing</a>
  <a href="/reviews">Reviews</a>
  <a href="/numbers">Numbers</a>
  <a href="/free-numbers">Free numbers</a>
  <a href="/api-docs">API</a>
  {% if user %}
  <a href="/profile">My account (${{ '%.2f'|format(user['balance']) }})</a>
  <a href="/logout">Log out</a>
  {% else %}
  <a href="/login">Sign in</a>
  <a href="/register">Get access</a>
  {% endif %}
</div>

{% with msgs = get_flashed_messages(with_categories=true) %}
{% if msgs %}
<div class="container flash-wrap">
  {% for cat, m in msgs %}<div class="flash {{ cat }}">{{ m }}</div>{% endfor %}
</div>
{% endif %}
{% endwith %}

<main>{{ body|safe }}</main>

<footer class="site-footer">
  <div class="footer-inner">
    <div class="footer-top">
      <div class="footer-brand">
        {{ logo|safe }}
        <p>Our online numbers are connected to mobile operators, allowing us to achieve a high level of privacy and trust when receiving online SMS messages.</p>
        <div class="footer-social">
          <a href="#" aria-label="facebook">f</a>
          <a href="#" aria-label="telegram">✈</a>
        </div>
      </div>
      <div class="footer-cols">
        <div>
          <h5>Support</h5>
          <ul>
            <li><a href="/faq">Instructions</a></li>
            <li><a href="/faq">Online support</a></li>
            <li><a href="/faq">support@onlinesms.io</a></li>
            <li><a href="/api-docs">API Documentation</a></li>
          </ul>
        </div>
        <div>
          <h5>OnlineSMS</h5>
          <ul>
            <li><a href="/">Receive SMS</a></li>
            <li><a href="/prices">Prices</a></li>
            <li><a href="/reviews">Reviews</a></li>
            <li><a href="/free-numbers">Free numbers</a></li>
          </ul>
        </div>
        <div>
          <h5>Partnership</h5>
          <ul>
            <li><a href="/api-docs">Integration with OnlineSMS</a></li>
            <li><a href="/faq">Referral program</a></li>
            <li><a href="/faq">Terms and conditions</a></li>
            <li><a href="/faq">Privacy policy</a></li>
            <li><a href="/faq">Refund policy</a></li>
          </ul>
        </div>
      </div>
    </div>
    <div class="footer-bottom">
      <span>&copy; {{ year }} OnlineSMS. All rights reserved.</span>
      <span><a href="/faq">Terms and conditions</a> &middot; <a href="/faq">Privacy policy</a> &middot; <a href="/faq">Refund policy</a> &middot; <a href="/admin">Admin</a></span>
    </div>
  </div>
</footer>
</body>
</html>"""

# --------------------------------------------------------------------------- #
#  Templates
# --------------------------------------------------------------------------- #

WIDGET_TPL = r"""
<div class="fw-wrap" id="fwWrap">
  <div class="fw-svcbar">
    <label class="fw-svc-label" for="fwService">Service</label>
    <select class="input" id="fwService" aria-label="Service"></select>
    <span class="fw-svc-note" id="fwSvcNote"></span>
  </div>
  <aside class="fw-col">
    <div class="fw-search"><input type="text" id="fwSearch" placeholder="Enter country" aria-label="Enter country"></div>
    <div class="fw-list" id="fwCountries"></div>
  </aside>
  <div class="fw-col">
    <div class="fw-col-label">Free numbers <button type="button" class="fw-gen" id="fwGen">Generate</button></div>
    <div class="fw-list" id="fwNumbers"><div class="fw-empty">Choose a country</div></div>
  </div>
  <div class="fw-col">
    <div class="fw-col-label">Messages <span class="fw-live" id="fwLive">● live</span></div>
    <div class="fw-messages" id="fwMessages"><div class="fw-empty">Pick a number to see messages</div></div>
  </div>
</div>
<script>initFreeWidget({{ fw|tojson }});</script>
"""


HOME_TPL = r"""
<section class="hero">
  <div class="container hero-inner">
    <div class="hero-grid">
      <div class="hero-copy">
        <h1>Temporary numbers<br><span class="brand">to receive SMS</span></h1>
        <p class="hero-lead">Virtual numbers for registering with messengers, social networks, and services — no need for a personal phone number. For testing, work, and data protection. Get a number and receive SMS messages quickly and anonymously.</p>
        <div class="hero-actions">
          <a class="btn btn-primary btn-lg" href="{{ '/numbers' if user else '/register' }}">Get access</a>
          <a class="btn btn-outline btn-lg" href="#try">Try it for free</a>
        </div>
      </div>
      <div class="hero-visual" aria-hidden="true">
        <div class="hero-visual-mask">
          <div class="hero-track">
            {% for i in range(2) %}{% for name, text in hero_sms %}
            <div class="hero-sms">
              <span class="hero-sms-ico">{{ name[0] }}</span>
              <div>
                <div class="hero-sms-name">{{ name }}</div>
                <div class="hero-sms-text">{{ text }}</div>
              </div>
            </div>
            {% endfor %}{% endfor %}
          </div>
        </div>
      </div>
    </div>
    <div class="hero-stats">
      <div class="stat"><b>1000+</b><span>SMS Receiving Services</span></div>
      <div class="stat"><b>{{ countries|length }}+</b><span>Countries for Numbers</span></div>
      <div class="stat"><b>13 Years</b><span>In the SMS Receiving Market</span></div>
      <div class="stat"><b>24/7</b><span>Service Support</span></div>
    </div>
  </div>
</section>

<section class="section white">
  <div class="container">
    <h2 class="sec-title">How does this work?</h2>
    <p class="sec-sub">Three easy steps to receive an SMS code</p>
    <div class="steps">
      <div class="step">
        <div class="step-inner">
          <div class="step-ico">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
          </div>
          <div>
            <h3>Choose a Service and Country</h3>
            <p>Specify which service you want to receive SMS for and select the country of the number.</p>
          </div>
        </div>
      </div>
      <div class="step">
        <div class="step-inner">
          <div class="step-ico">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>
          </div>
          <div>
            <h3>Copy the number</h3>
            <p>Enter the received number into the registration form - on the website or in the app.</p>
          </div>
        </div>
      </div>
      <div class="step">
        <div class="step-inner">
          <div class="step-ico">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/></svg>
          </div>
          <div>
            <h3>Get the code</h3>
            <p>Your SMS verification code will arrive within seconds. Copy it and complete the verification.</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>

<section class="section grad" id="try-sec">
  <div class="container">
    <h2 class="sec-title" id="try">Free virtual numbers</h2>
    <p class="sec-sub">Pick a country — a number is allocated for 15 minutes and incoming SMS appears live</p>
    {% if top_svc and cards %}
    <div class="cty-head">
      <span class="cty-head-svc">{{ top_svc.icon }} {{ top_svc.name }}</span>
      <span class="cty-head-note">Most ranges · {{ cards|length }} countries</span>
    </div>
    <div class="cty-grid">
      {% for c in cards %}
      <a class="cty-card" href="/inbox?service={{ top_svc.slug }}&amp;country={{ c.code }}">
        <span class="cty-flag">{{ c.flag }}</span>
        <span class="cty-name">{{ c.name }}</span>
        <span class="cty-count">{{ c.count }} numbers</span>
        <span class="cty-open">Open inbox →</span>
      </a>
      {% endfor %}
    </div>
    {% else %}
    <div class="fw-empty">Numbers are loading right now — please refresh in a moment.</div>
    {% endif %}
    <script>
    (function(){
      document.querySelectorAll('.cty-card').forEach(function(a){
        a.addEventListener('click', function(){
          if (a.classList.contains('busy')) return;
          a.classList.add('busy');
          var t = a.querySelector('.cty-open');
          if (t) t.textContent = 'Allocating…';
        });
      });
    })();
    </script>

    <div class="social-block">
      <h3>Sign in with social networks</h3>
      <div class="social-row">
        <a class="social-btn" href="/register" aria-label="Google">G</a>
        <a class="social-btn" href="/register" aria-label="Telegram">✈</a>
        <a class="social-btn" href="/register" aria-label="Facebook">f</a>
        <a class="social-btn" href="/register" aria-label="Apple"></a>
        <a class="social-btn" href="/register" aria-label="VK">VK</a>
      </div>
      <p class="social-note">By logging into the service, you accept <a href="/faq">Public offer</a>, <a href="/faq">Personal data</a> And <a href="/faq">Returns Policy</a></p>
    </div>
  </div>
</section>

<section class="section soft" id="price">
  <div class="container">
    <h2 class="sec-title">Free virtual numbers for receiving SMS-messages and SMS-activation</h2>
    <p class="tariff-sub" style="text-align:center">Every number is 100% free — no payment and no balance needed.</p>
    <div class="tariff-select-row">
      <a class="country-select" href="/prices">
        <span>🌍</span><span class="lbl">{{ countries|length }} countries</span><span style="color:var(--g500)">▾</span>
      </a>
    </div>
    <div class="tariff-grid">
      <div class="tariff-card">
        <span class="tariff-tag">Free</span>
        <h3>15-minute Number</h3>
        <p class="tariff-desc">Receive unlimited SMS from one service for 15 minutes</p>
        <div class="tariff-price-box">
          <span class="tariff-price">${{ '%.2f'|format(min_price) }}</span>
          <span class="tariff-price-label">free / number</span>
        </div>
        <ul class="check-list">
          <li><span class="tick">✓</span><span>More than 20 million numbers</span></li>
          <li><span class="tick">✓</span><span>{{ countries|length }} countries available</span></li>
          <li><span class="tick">✓</span><span>No payment required</span></li>
        </ul>
        <a class="btn btn-primary btn-block" href="/numbers">Get a number</a>
      </div>
    </div>
  </div>
</section>

<section class="section white">
  <div class="container">
    <h2 class="sec-title">Frequently asked Questions</h2>
    <div class="faq-list">
      {% for q, a in faq %}
      <article class="faq-item">
        <div class="faq-q"><span>{{ q }}</span><span class="faq-plus"></span></div>
        <div class="faq-a">{{ a }}</div>
      </article>
      {% endfor %}
    </div>
  </div>
</section>
"""


NUMBERS_TPL = r"""
<div class="container page-head">
  <h1>Receive SMS</h1>
  <p>Pick a service — countries with the most number ranges are shown first.</p>
</div>
<div class="container page-body">
  <div class="chips">
    {% for s in services %}
    <a class="chip {{ 'active' if svc and s.slug == svc.slug else '' }}" href="/numbers?service={{ s.slug }}">{{ s.icon }} {{ s.name }} <span style="color:var(--g500);font-size:12px">({{ s.range_count }})</span></a>
    {% endfor %}
  </div>

  {% if api_error %}
  <div class="panel" style="margin-top:18px">
    <h3>Numbers are loading slowly</h3>
    <p>The number service did not answer just now. Refresh the page in a minute, or pick another service.</p>
  </div>
  {% elif rows %}
  <div class="country-grid">
    {% for r in rows %}
    <div class="ccard">
      <div class="cc-top">
        <span class="cc-flag">{{ r.c.flag }}</span>
        <div>
          <div class="cc-name">{{ r.c.name }}<span class="cc-badge">{{ r.count }} range{{ '' if r.count == 1 else 's' }}</span></div>
          <div class="cc-meta">{{ r.range }}</div>
        </div>
      </div>
      <div class="cc-price">${{ '%.2f'|format(r.price) }} <small>15-min number</small></div>
      <div class="cc-actions">
        <form method="post" action="/get-number">
          <input type="hidden" name="service" value="{{ svc.sid }}">
          <select class="input cc-range" name="rid">
            {% for i in range(r.ranges|length) %}
            <option value="{{ r.rids[i] }}">{{ r.ranges[i] }}</option>
            {% endfor %}
          </select>
          <input type="hidden" name="mode" value="once">
          <button class="btn btn-primary btn-sm" type="submit">Get number</button>
        </form>
      </div>
    </div>
    {% endfor %}
  </div>
  {% else %}
  <div class="panel" style="margin-top:18px">
    <h3>No numbers in this service right now</h3>
    <p>This service has no free ranges at the moment — pick another service above.</p>
  </div>
  {% endif %}
</div>
"""


PRICES_TPL = r"""
<div class="container page-head">
  <h1>Prices</h1>
  <p>Prices for a 15-minute number, in USD. Countries with the most ranges come first.</p>
</div>
<div class="container page-body">
  <div class="chips">
    {% for s in services %}
    <a class="chip {{ 'active' if svc and s.slug == svc.slug else '' }}" href="/prices?service={{ s.slug }}">{{ s.icon }} {{ s.name }}</a>
    {% endfor %}
  </div>
  <div class="table-wrap">
    <table>
      <thead>
        <tr><th>Country</th><th>Ranges</th><th>15-min number</th><th></th></tr>
      </thead>
      <tbody>
        {% for r in rows %}
        <tr>
          <td>{{ r.c.flag }} {{ r.c.name }}</td>
          <td class="num">{{ r.count }}</td>
          <td class="num price-cell">${{ '%.2f'|format(r.price) }}</td>
          <td>
            <form method="post" action="/get-number" style="display:inline-flex;gap:6px;align-items:center">
              <input type="hidden" name="service" value="{{ svc.sid }}">
              <select class="input cc-range" name="rid" style="margin:0;width:150px">
                {% for i in range(r.ranges|length) %}
                <option value="{{ r.rids[i] }}">{{ r.ranges[i] }}</option>
                {% endfor %}
              </select>
              <input type="hidden" name="mode" value="once">
              <button class="btn btn-primary btn-sm" type="submit">Get number</button>
            </form>
          </td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
</div>
"""


FREE_TPL = r"""
<div class="container page-head">
  <h1>Free numbers</h1>
  <p>Public numbers that receive messages from several services. Shared between all users — don't use them for private accounts.</p>
</div>
<div class="container page-body">
  {% if pool %}
  <div class="panel" style="margin-bottom:18px">
    <h3>Latest received messages (public pool)</h3>
    <div class="table-wrap" style="margin-top:12px">
      <table>
        <thead>
          <tr><th>Number</th><th>Country</th><th>Sender</th><th>Message</th><th>Time</th></tr>
        </thead>
        <tbody>
          {% for o in pool %}
          <tr>
            <td><code>{{ o.number }}</code></td>
            <td>{{ o.country.flag }} {{ o.country.name }}</td>
            <td>{{ o.sender }}</td>
            <td>{{ o.text }}</td>
            <td>{{ o.time }}</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
  </div>
  {% else %}
  <div class="panel" style="margin-bottom:18px">
    <h3>No public messages right now</h3>
    <p>New public codes show up here as soon as someone receives an SMS.</p>
  </div>
  {% endif %}

  <h2 class="sec-title" style="margin-top:26px">Browse public numbers</h2>
  {{ widget|safe }}
  <div class="panel" style="margin-top:20px">
    <h3>How to use a free number</h3>
    <p>Pick a country on the left, choose a number and open its messages. Enter the number in the service you are signing up for and the confirmation code will appear in the messages column.</p>
  </div>
</div>
"""


RECEIVE_TPL = r"""
<div class="container page-body">
  <div class="recv-grid">
    <div>
      <div class="panel">
        <div class="recv-tags">
          <span class="recv-tag">{{ svc.icon }} {{ svc.name }}</span>
          <span class="recv-tag green">{{ country.flag }} {{ country.name }} · 15 min</span>
        </div>
        <div class="phone-row">
          <span class="phone" id="phone">{{ order['phone'] }}</span>
          <button class="btn btn-outline btn-sm" type="button" id="copyBtn">Copy</button>
        </div>
        <div class="timer-row">
          <span class="timer-label">Expires in <span class="timer-val" id="timer">--:--</span></span></span>
          <div class="bar"><i id="bar"></i></div>
        </div>
        <div class="recv-actions">
          <form method="post" action="/cancel/{{ order['id'] }}">
            <button class="btn btn-outline btn-sm" type="submit">Cancel number</button>
          </form>
          <form method="post" action="/extend/{{ order['id'] }}">
            <button class="btn btn-outline btn-sm" type="submit">Extend +15 min{% if extend_price > 0 %} - ${{ '%.2f'|format(extend_price) }}{% endif %}</button>
          </form>
        </div>
      </div>

      <div class="panel" style="margin-top:16px">
        <h3>How to use it</h3>
        <p>Open {{ svc.name }}, enter the number above in the phone field and request a code. The message appears on this page automatically — usually within 5–20 seconds.</p>
      </div>

      <div class="panel" style="margin-top:16px">
        <h3>Order details</h3>
        <p style="margin:0">Order <b>#{{ order['id'] }}</b> · range <code>{{ order['range_code'] or order['rid'] or '—' }}</code> · price <b>{% if order['price'] and order['price'] > 0 %}${{ '%.2f'|format(order['price']) }}{% else %}Free{% endif %}</b></p>
      </div>
    </div>

    <div class="panel">
      <h3>Incoming messages</h3>
      <div class="msgs" id="msgs">
        <div class="empty" id="empty">Waiting for SMS…</div>
      </div>
    </div>
  </div>
</div>

<script>
(function(){
  var orderId = {{ order['id'] }};
  var total = {{ total_seconds }};
  var msgsEl = document.getElementById('msgs');
  var timerEl = document.getElementById('timer');
  var barEl = document.getElementById('bar');
  var phone = document.getElementById('phone').textContent.trim();
  var lastCount = 0;

  document.getElementById('copyBtn').addEventListener('click', function(){
    copyText(phone, this);
  });

  function render(list){
    if (!list.length || list.length === lastCount) return;
    lastCount = list.length;
    var empty = document.getElementById('empty');
    if (empty) empty.remove();
    msgsEl.innerHTML = list.map(function(m){
      var safe = String(m.text).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
      return '<div class="msg"><div class="sender">' + m.sender + '</div>' +
             '<div class="text">' + safe + '</div></div>';
    }).join('');
  }

  function poll(){
    fetch('/api/order/' + orderId).then(function(r){ return r.json(); }).then(function(d){
      if (!d.ok) return;
      if (d.messages) render(d.messages);
      timerEl.textContent = fmtTime(d.seconds_left);
      var pct = total > 0 ? Math.max(0, Math.min(100, (d.seconds_left / total) * 100)) : 0;
      barEl.style.width = pct + '%';
      if (d.status !== 'active'){
        if (!document.getElementById('empty')){
          var note = document.getElementById('statusNote');
          if (!note){
            msgsEl.insertAdjacentHTML('beforeend', '<div class="empty" id="statusNote">This number is ' + d.status + '.</div>');
          }
        }
      }
    }).catch(function(){});
  }

  poll();
  setInterval(poll, 2500);
})();
</script>
"""


API_DOCS_TPL = r"""
<div class="container page-head">
  <h1>API documentation</h1>
  <p>REST API for ordering numbers and reading incoming SMS. Base URL: <code>{{ base_url }}</code></p>
</div>
<div class="container page-body">

  <div class="doc-sec">
    <h3><span class="endpoint get">GET</span> /api/services</h3>
    <p>List the services you can receive SMS for, with the number of live ranges.</p>
<pre>curl {{ base_url }}/api/services</pre>
  </div>

  <div class="doc-sec">
    <h3><span class="endpoint get">GET</span> /api/ranges/&lt;service&gt;</h3>
    <p>List the live number ranges for one service, with country and price.</p>
<pre>curl {{ base_url }}/api/ranges/telegram</pre>
  </div>

  <div class="doc-sec">
    <h3><span class="endpoint post">POST</span> /api/get-number</h3>
    <p>Order a real number from a range. Returns the order id, the phone number and the expiry timestamp.</p>
<pre>curl -X POST {{ base_url }}/api/get-number \
  -H "Content-Type: application/json" \
  -d '{"service":"Telegram","rid":"96096"}'

{"ok": true, "id": 12, "phone": "9609629059", "price": 0.35, "expires_at": 1766000000}</pre>
  </div>

  <div class="doc-sec">
    <h3><span class="endpoint get">GET</span> /api/order/&lt;id&gt;</h3>
    <p>Read the order status, the seconds left and the list of received messages.</p>
<pre>curl {{ base_url }}/api/order/12

{"ok": true, "id": 12, "phone": "9609629059", "status": "active",
 "seconds_left": 812, "messages": [{"text": "Your code is 482913...", "sender": "Telegram"}]}</pre>
  </div>

  <div class="doc-sec">
    <h3><span class="endpoint get">GET</span> /api/pool</h3>
    <p>Latest OTP messages received on public numbers.</p>
<pre>curl {{ base_url }}/api/pool</pre>
  </div>

  <div class="doc-sec">
    <h3>Errors</h3>
    <p>On failure the API returns <code>{"ok": false, "error": "..."}</code> with an HTTP&nbsp;400 or 404 status.</p>
  </div>
</div>
"""


FAQ_TPL = r"""
<div class="container page-head">
  <h1>Frequently asked Questions</h1>
  <p>Short answers about temporary numbers, timing and billing.</p>
</div>
<div class="container page-body">
  <div class="faq-list">
    {% for q, a in faq %}
    <article class="faq-item">
      <div class="faq-q"><span>{{ q }}</span><span class="faq-plus"></span></div>
      <div class="faq-a">{{ a }}</div>
    </article>
    {% endfor %}
  </div>
</div>
"""


REVIEWS_TPL = r"""
<div class="container page-head">
  <h1>Reviews</h1>
  <p>What people say about OnlineSMS — temporary numbers for receiving SMS.</p>
</div>
<div class="container page-body">
  <div class="grid-3">
    {% for name, country, stars, text in reviews %}
    <div class="review-card">
      <div class="review-stars">{{ '★' * stars }}{{ '☆' * (5 - stars) }}</div>
      <p>{{ text }}</p>
      <div class="review-who"><b>{{ name }}</b> · {{ country }}</div>
    </div>
    {% endfor %}
  </div>
</div>
"""


LOGIN_TPL = r"""
<div class="container">
  <div class="auth-card">
    <h1>Sign in</h1>
    <p class="sub">Log in to your OnlineSMS account.</p>
    <form method="post" action="/login">
      <div class="field">
        <label for="username">Username</label>
        <input class="input" type="text" id="username" name="username" required>
      </div>
      <div class="field">
        <label for="password">Password</label>
        <input class="input" type="password" id="password" name="password" required>
      </div>
      <button class="btn btn-primary btn-block" type="submit">Sign in</button>
    </form>
    <div class="auth-foot">No account? <a href="/register">Sign up</a></div>
  </div>
</div>
"""


REGISTER_TPL = r"""
<div class="container">
  <div class="auth-card">
    <h1>Sign up</h1>
    <p class="sub">Create an account and get a $100 demo balance.</p>
    <form method="post" action="/register">
      <div class="field">
        <label for="username">Username</label>
        <input class="input" type="text" id="username" name="username" required>
      </div>
      <div class="field">
        <label for="password">Password</label>
        <input class="input" type="password" id="password" name="password" required>
      </div>
      <button class="btn btn-primary btn-block" type="submit">Sign up</button>
    </form>
    <div class="auth-foot">Already have an account? <a href="/login">Sign in</a></div>
  </div>
</div>
"""


PROFILE_TPL = r"""
<div class="container page-head">
  <h1>My account</h1>
  <p>Signed in as <b>{{ user['username'] }}</b></p>
</div>
<div class="container page-body">
  <div class="kv">
    <div class="panel"><b>${{ '%.2f'|format(user['balance']) }}</b><span>Balance</span></div>
    <div class="panel"><b>{{ stats.total }}</b><span>Orders</span></div>
    <div class="panel"><b>{{ stats.active }}</b><span>Active numbers</span></div>
  </div>

  <div class="panel">
    <h3>Order history</h3>
    {% if orders %}
    <div class="table-wrap" style="margin-top:12px">
      <table>
        <thead>
          <tr><th>#</th><th>Number</th><th>Service</th><th>Country</th><th>Price</th><th>Status</th><th></th></tr>
        </thead>
        <tbody>
          {% for o in orders %}
          <tr>
            <td class="num">{{ o['id'] }}</td>
            <td>{{ o['phone'] }}</td>
            <td>{{ o['service'] }}</td>
            <td>{{ o['country'] }}</td>
            <td class="num">${{ '%.2f'|format(o['price']) }}</td>
            <td><span class="badge {{ o['status'] }}">{{ o['status'] }}</span></td>
            <td><a class="btn btn-outline btn-sm" href="/receive/{{ o['id'] }}">Open</a></td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
    {% else %}
    <p style="margin-top:10px">No orders yet. <a href="/numbers">Get a number</a></p>
    {% endif %}
  </div>
</div>
"""

@app.template_filter("ts")
def _ts_filter(value):
    try:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(int(value)))
    except (TypeError, ValueError, OSError):
        return ""


@app.context_processor
def inject_globals():
    return dict(year=time.strftime("%Y"))


def free_widget_html(service_slug=None):
    return render_template_string(WIDGET_TPL, fw=widget_payload(service_slug))


def render_page(title, body_tpl, **ctx):
    user = ctx.pop("user", None) or current_user()
    base = dict(title=title, user=user, active=request.path, logo=LOGO)
    merged = dict(base)
    merged.update(ctx)
    body = render_template_string(body_tpl, **merged)
    return render_template_string(BASE, body=body, css=CSS, js=JS, **base)


ADMIN_LOGIN_TPL = r"""
<div class="container">
  <div class="auth-card">
    <h1>Admin login</h1>
    <p class="sub">Sign in to the OnlineSMS control panel.</p>
    <form method="post" action="/admin/login">
      <div class="field">
        <label for="admin_username">Username</label>
        <input class="input" type="text" id="admin_username" name="username" autocomplete="username" required>
      </div>
      <div class="field">
        <label for="admin_password">Password</label>
        <input class="input" type="password" id="admin_password" name="password" autocomplete="current-password" required>
      </div>
      <button class="btn btn-primary btn-block" type="submit">Sign in</button>
    </form>
  </div>
</div>
"""

ADMIN_NAV = r"""
<div class="container">
  <div class="admin-tabs" style="padding-top:18px">
    <a class="chip {{ 'active' if active == '/admin' else '' }}" href="/admin">Dashboard</a>
    <a class="chip {{ 'active' if active == '/admin/users' else '' }}" href="/admin/users">Users</a>
    <a class="chip {{ 'active' if active == '/admin/orders' else '' }}" href="/admin/orders">Orders</a>
    <a class="chip {{ 'active' if active == '/admin/messages' else '' }}" href="/admin/messages">Messages</a>
    <a class="chip {{ 'active' if active == '/admin/services' else '' }}" href="/admin/services">Services</a>
    <a class="chip {{ 'active' if active == '/admin/countries' else '' }}" href="/admin/countries">Countries</a>
    <a class="chip {{ 'active' if active == '/admin/settings' else '' }}" href="/admin/settings">Settings</a>
    <a class="chip" href="/admin/logout">Logout</a>
  </div>
</div>
"""

ADMIN_DASH_TPL = r"""
<div class="container page-head">
  <h1>Admin panel</h1>
  <p>Users, orders, messages, services, countries and settings — all managed from here.</p>
</div>
<div class="container page-body">
  <div class="kv">
    <div class="panel"><b>{{ stats.users }}</b><span>Users</span></div>
    <div class="panel"><b>{{ stats.orders }}</b><span>Orders</span></div>
    <div class="panel"><b>{{ stats.active }}</b><span>Active numbers</span></div>
  </div>
  <div class="kv">
    <div class="panel"><b>${{ '%.2f'|format(stats.revenue) }}</b><span>Order value</span></div>
    <div class="panel"><b>{{ stats.messages }}</b><span>Messages</span></div>
    <div class="panel"><b>{{ 'Connected' if provider_ok else 'Offline' }}</b><span>Number provider</span></div>
  </div>
  <div class="panel" style="margin-bottom:18px">
    <h3>Number provider</h3>
    <p>{{ service_count }} live services &middot; {{ range_count }} live ranges &middot; Free mode: <b>{{ 'ON' if free_mode else 'OFF' }}</b>{% if provider_error %} &mdash; <b style="color:#ef4444">{{ provider_error }}</b>{% endif %}</p>
  </div>

  <div class="panel" style="margin-bottom:18px">
    <h3>Latest orders</h3>
    {% if recent_orders %}
    <div class="table-wrap" style="margin-top:12px">
      <table class="admin-table">
        <thead><tr><th>#</th><th>User</th><th>Number</th><th>Service</th><th>Price</th><th>Status</th><th>Created</th></tr></thead>
        <tbody>
          {% for o in recent_orders %}
          <tr>
            <td class="num">{{ o['id'] }}</td>
            <td>{{ o['username'] or '—' }}</td>
            <td>{{ o['phone'] }}</td>
            <td>{{ o['service'] }}</td>
            <td class="num">${{ '%.2f'|format(o['price']) }}</td>
            <td><span class="badge {{ o['status'] }}">{{ o['status'] }}</span></td>
            <td>{{ o['created_at']|ts }}</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
    {% else %}
    <p style="margin-top:10px">No orders yet.</p>
    {% endif %}
  </div>

  <div class="panel">
    <h3>Latest users</h3>
    {% if recent_users %}
    <div class="table-wrap" style="margin-top:12px">
      <table class="admin-table">
        <thead><tr><th>#</th><th>Username</th><th>Balance</th><th>Joined</th><th>Status</th></tr></thead>
        <tbody>
          {% for u in recent_users %}
          <tr>
            <td class="num">{{ u['id'] }}</td>
            <td>{{ u['username'] }}</td>
            <td class="num">${{ '%.2f'|format(u['balance']) }}</td>
            <td>{{ u['created_at']|ts }}</td>
            <td>{{ 'blocked' if u['blocked'] else 'active' }}</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
    {% else %}
    <p style="margin-top:10px">No users yet.</p>
    {% endif %}
  </div>
</div>
"""

ADMIN_USERS_TPL = r"""
<div class="container page-head">
  <h1>Users</h1>
  <p>{{ users|length }} registered user{{ '' if users|length == 1 else 's' }}. Add or set a balance, block, or delete.</p>
</div>
<div class="container page-body">
  <div class="table-wrap">
    <table class="admin-table">
      <thead>
        <tr><th>#</th><th>Username</th><th>Balance</th><th>Orders</th><th>Joined</th><th>Status</th><th>Actions</th></tr>
      </thead>
      <tbody>
        {% for u in users %}
        <tr>
          <td class="num">{{ u['id'] }}</td>
          <td>{{ u['username'] }}</td>
          <td class="num">${{ '%.2f'|format(u['balance']) }}</td>
          <td class="num">{{ u['orders'] }}</td>
          <td>{{ u['created_at']|ts }}</td>
          <td>{{ 'blocked' if u['blocked'] else 'active' }}</td>
          <td>
            <form class="admin-form" method="post" action="/admin/users/{{ u['id'] }}/balance">
              <input class="input" style="width:96px" type="number" step="0.01" name="amount" placeholder="10.00" required>
              <select class="input" style="width:76px" name="mode">
                <option value="add">add</option>
                <option value="set">set</option>
              </select>
              <button class="btn btn-primary btn-sm" type="submit">Save</button>
            </form>
            <form class="admin-form" method="post" action="/admin/users/{{ u['id'] }}/toggle" style="margin-left:6px">
              <button class="btn btn-outline btn-sm" type="submit">{{ 'Unblock' if u['blocked'] else 'Block' }}</button>
            </form>
            <form class="admin-form" method="post" action="/admin/users/{{ u['id'] }}/delete" style="margin-left:6px"
                  onsubmit="return confirm('Delete this user and all of their orders?')">
              <button class="btn btn-outline btn-sm" type="submit">Delete</button>
            </form>
          </td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
</div>
"""

ADMIN_ORDERS_TPL = r"""
<div class="container page-head">
  <h1>Orders</h1>
  <p>{{ orders|length }} order{{ '' if orders|length == 1 else 's' }} shown. Cancel refunds the price back to the user.</p>
</div>
<div class="container page-body">
  <form method="get" action="/admin/orders" class="admin-form" style="margin-bottom:16px">
    <input class="input" type="text" name="q" value="{{ q }}" placeholder="phone / service / user" style="width:220px">
    <select class="input" name="status" style="width:150px">
      <option value="">all statuses</option>
      <option value="active" {{ 'selected' if status == 'active' else '' }}>active</option>
      <option value="expired" {{ 'selected' if status == 'expired' else '' }}>expired</option>
      <option value="canceled" {{ 'selected' if status == 'canceled' else '' }}>canceled</option>
    </select>
    <button class="btn btn-primary btn-sm" type="submit">Filter</button>
  </form>
  <div class="table-wrap">
    <table class="admin-table">
      <thead>
        <tr><th>#</th><th>User</th><th>Number</th><th>Service</th><th>Country</th><th>Price</th><th>Status</th><th>Created</th><th>Actions</th></tr>
      </thead>
      <tbody>
        {% for o in orders %}
        <tr>
          <td class="num">{{ o['id'] }}</td>
          <td>{{ o['username'] or '—' }}</td>
          <td>{{ o['phone'] }}</td>
          <td>{{ o['service'] }}</td>
          <td>{{ o['country'] }}</td>
          <td class="num">${{ '%.2f'|format(o['price']) }}</td>
          <td><span class="badge {{ o['status'] }}">{{ o['status'] }}</span></td>
          <td>{{ o['created_at']|ts }}</td>
          <td>
            <a class="btn btn-outline btn-sm" href="/receive/{{ o['id'] }}">Open</a>
            {% if o['status'] == 'active' %}
            <form class="admin-form" method="post" action="/admin/orders/{{ o['id'] }}/cancel" style="margin-left:6px">
              <button class="btn btn-outline btn-sm" type="submit">Cancel + refund</button>
            </form>
            {% endif %}
            <form class="admin-form" method="post" action="/admin/orders/{{ o['id'] }}/delete" style="margin-left:6px"
                  onsubmit="return confirm('Delete this order and its messages?')">
              <button class="btn btn-outline btn-sm" type="submit">Delete</button>
            </form>
          </td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
</div>
"""

ADMIN_MESSAGES_TPL = r"""
<div class="container page-head">
  <h1>Messages</h1>
  <p>Last {{ messages|length }} SMS received on ordered numbers.</p>
</div>
<div class="container page-body">
  <div class="table-wrap">
    <table class="admin-table">
      <thead><tr><th>#</th><th>Order</th><th>Number</th><th>Service</th><th>Text</th><th>Time</th><th></th></tr></thead>
      <tbody>
        {% for m in messages %}
        <tr>
          <td class="num">{{ m['id'] }}</td>
          <td class="num">{{ m['order_id'] }}</td>
          <td>{{ m['phone'] or '—' }}</td>
          <td>{{ m['service'] or '—' }}</td>
          <td style="max-width:420px;word-break:break-word">{{ m['text'] }}</td>
          <td>{{ m['created_at']|ts }}</td>
          <td>
            <form class="admin-form" method="post" action="/admin/messages/{{ m['id'] }}/delete">
              <button class="btn btn-outline btn-sm" type="submit">Delete</button>
            </form>
          </td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
</div>
"""

ADMIN_SERVICES_TPL = r"""
<div class="container page-head">
  <h1>Services</h1>
  <p>Hide a service, change its name and icon, or pick which service's countries are shown on the home page.</p>
</div>
<div class="container page-body">
  <div class="table-wrap">
    <table class="admin-table">
      <thead><tr><th>Provider id</th><th>Slug</th><th>Ranges</th><th>Display name / icon</th><th>Home page</th><th>Visible</th></tr></thead>
      <tbody>
        {% for s in services %}
        <tr>
          <td>{{ s.sid }}</td>
          <td><code>{{ s.slug }}</code></td>
          <td class="num">{{ s.ranges }}</td>
          <td>
            <form class="admin-form" method="post" action="/admin/services/save">
              <input type="hidden" name="slug" value="{{ s.slug }}">
              <input class="input" style="width:150px" type="text" name="name" value="{{ s.name }}" placeholder="Name">
              <input class="input" style="width:64px" type="text" name="icon" value="{{ s.icon }}" placeholder="Icon">
              <button class="btn btn-primary btn-sm" type="submit">Save</button>
            </form>
          </td>
          <td>
            <form class="admin-form" method="post" action="/admin/services/home">
              <input type="hidden" name="slug" value="{{ s.slug }}">
              <button class="btn {{ 'btn-primary' if s.slug == home_slug else 'btn-outline' }} btn-sm" type="submit">{{ 'On home page ✓' if s.slug == home_slug else 'Show on home' }}</button>
            </form>
          </td>
          <td>
            <form class="admin-form" method="post" action="/admin/services/toggle">
              <input type="hidden" name="slug" value="{{ s.slug }}">
              <button class="btn btn-outline btn-sm" type="submit">{{ 'Show' if s.hidden else 'Hide' }}</button>
            </form>
          </td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
</div>
"""

ADMIN_COUNTRIES_TPL = r"""
<div class="container page-head">
  <h1>Countries</h1>
  <p>Countries hidden here disappear from the numbers, prices and widget lists.</p>
</div>
<div class="container page-body">
  <div class="table-wrap">
    <table class="admin-table">
      <thead><tr><th>Code</th><th>Country</th><th>Dial</th><th>Visible</th></tr></thead>
      <tbody>
        {% for c in countries %}
        <tr>
          <td>{{ c.code }}</td>
          <td>{{ c.flag }} {{ c.name }}</td>
          <td>{{ c.dial }}</td>
          <td>
            <form class="admin-form" method="post" action="/admin/countries/toggle">
              <input type="hidden" name="code" value="{{ c.code }}">
              <button class="btn btn-outline btn-sm" type="submit">{{ 'Show' if c.hidden else 'Hide' }}</button>
            </form>
          </td>
        </tr>
        {% endfor %}
      </tbody>
    </table>
  </div>
</div>
"""

ADMIN_SETTINGS_TPL = r"""
<div class="container page-head">
  <h1>Settings</h1>
  <p>Provider API key, admin login and site-wide options.</p>
</div>
<div class="container page-body">
  <div class="kv">
    <div class="panel"><b>{{ 'Connected' if api_ok else 'Not connected' }}</b><span>Provider status</span></div>
    <div class="panel"><b>{{ service_count }}</b><span>Live services</span></div>
    <div class="panel"><b>{{ range_count }}</b><span>Live ranges</span></div>
  </div>

  <div class="panel" style="margin-bottom:18px">
    <h3>Pricing</h3>
    <p>{% if pricing.free %}<b style="color:#22c55e">Free mode is ON</b> — every number costs $0.00 for users.{% else %}Paid mode — prices use the rules below.{% endif %}</p>
    <form method="post" action="/admin/settings" style="margin-top:14px">
      <input type="hidden" name="action" value="pricing">
      <div class="field">
        <label><input type="checkbox" name="free_mode" value="1" {% if pricing.free %}checked{% endif %}> Free mode (all numbers are free)</label>
      </div>
      <div class="field">
        <label for="price_multiplier">Price multiplier (1 = default, 0.5 = half price, 2 = double)</label>
        <input class="input" type="number" step="0.01" min="0.01" id="price_multiplier" name="price_multiplier" value="{{ pricing.multiplier }}">
      </div>
      <div class="field">
        <label for="fixed_price_once">Fixed price — one-time number (0 = default pricing)</label>
        <input class="input" type="number" step="0.01" min="0" id="fixed_price_once" name="fixed_price_once" value="{{ pricing.fixed_once }}">
      </div>
      <button class="btn btn-primary" type="submit">Save pricing</button>
    </form>
  </div>

  <div class="panel" style="margin-bottom:18px">
    <h3>Number provider API key</h3>
    <p>Current key: <code>{{ masked_key }}</code>{% if api_error %} &mdash; <b style="color:#ef4444">{{ api_error }}</b>{% endif %}</p>
    <form method="post" action="/admin/settings" style="margin-top:14px">
      <input type="hidden" name="action" value="api_key">
      <div class="field">
        <label for="api_key">New API key</label>
        <input class="input" type="text" id="api_key" name="api_key" placeholder="paste the new key" required>
      </div>
      <button class="btn btn-primary" type="submit">Save key</button>
    </form>
  </div>

  <div class="panel" style="margin-bottom:18px">
    <h3>Admin login</h3>
    <p>Current admin username: <b>{{ admin_user }}</b></p>
    <form method="post" action="/admin/settings" style="margin-top:14px">
      <input type="hidden" name="action" value="admin">
      <div class="field">
        <label for="admin_user">New username</label>
        <input class="input" type="text" id="admin_user" name="admin_user" value="{{ admin_user }}" required>
      </div>
      <div class="field">
        <label for="new_password">New password (leave empty to keep)</label>
        <input class="input" type="password" id="new_password" name="new_password" autocomplete="new-password">
      </div>
      <div class="field">
        <label for="current_password">Current password</label>
        <input class="input" type="password" id="current_password" name="current_password" required>
      </div>
      <button class="btn btn-primary" type="submit">Update login</button>
    </form>
  </div>

  <div class="panel">
    <h3>Visibility</h3>
    <p>Hidden services: {{ hidden_services|length }} &middot; hidden countries: {{ hidden_countries|length }}</p>
    <form method="post" action="/admin/settings" style="margin-top:14px">
      <input type="hidden" name="action" value="reset_visibility">
      <button class="btn btn-outline" type="submit">Show every service and country again</button>
    </form>
  </div>
</div>
"""


# --------------------------------------------------------------------------- #
#  Admin helpers + routes
# --------------------------------------------------------------------------- #

def admin_logged_in():
    return bool(session.get("admin_ok"))


def admin_credentials():
    username = get_setting("admin_user") or "admin"
    pw_hash = get_setting("admin_pass_hash") or ""
    if not pw_hash:
        pw_hash = generate_password_hash("Admin@123")
        try:
            put_setting("admin_pass_hash", pw_hash)
        except sqlite3.Error:
            pass
    return username, pw_hash


def admin_page(title, tpl, **ctx):
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    return render_page(title, ADMIN_NAV + tpl, **ctx)


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        want_user, want_hash = admin_credentials()
        if username == want_user and check_password_hash(want_hash, password):
            session["admin_ok"] = True
            return redirect(url_for("admin"))
        flash("Wrong admin username or password.", "error")
        return redirect(url_for("admin_login"))
    if admin_logged_in():
        return redirect(url_for("admin"))
    return render_page("Admin login", ADMIN_LOGIN_TPL)


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin_ok", None)
    flash("Logged out of the admin panel.", "ok")
    return redirect(url_for("admin_login"))


@app.route("/admin")
def admin():
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    con = db()
    stats = dict(
        users=con.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"],
        orders=con.execute("SELECT COUNT(*) AS c FROM orders").fetchone()["c"],
        active=con.execute("SELECT COUNT(*) AS c FROM orders WHERE status = 'active'").fetchone()["c"],
        revenue=con.execute("SELECT COALESCE(SUM(price), 0) AS s FROM orders WHERE status != 'canceled'").fetchone()["s"],
        messages=con.execute("SELECT COUNT(*) AS c FROM messages").fetchone()["c"],
    )
    recent_orders = con.execute(
        "SELECT o.*, u.username FROM orders o LEFT JOIN users u ON u.id = o.user_id "
        "ORDER BY o.id DESC LIMIT 15"
    ).fetchall()
    recent_users = con.execute("SELECT * FROM users ORDER BY id DESC LIMIT 10").fetchall()
    services, err = ax_services()
    return admin_page(
        "Admin", ADMIN_DASH_TPL,
        stats=stats,
        recent_orders=recent_orders,
        recent_users=recent_users,
        provider_ok=(err is None and bool(services)),
        provider_error=err,
        service_count=len(services),
        range_count=sum(len(x["ranges"]) for x in services),
        free_mode=pricing_config()["free"],
    )


# ---- users ----

@app.route("/admin/users")
def admin_users():
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    rows = db().execute(
        "SELECT u.*, (SELECT COUNT(*) FROM orders o WHERE o.user_id = u.id) AS orders "
        "FROM users u ORDER BY u.id DESC LIMIT 500"
    ).fetchall()
    return admin_page("Users", ADMIN_USERS_TPL, users=rows)


@app.route("/admin/users/<int:uid>/balance", methods=["POST"])
def admin_user_balance(uid):
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    try:
        amount = float(request.form.get("amount") or "0")
    except ValueError:
        amount = 0.0
    mode = request.form.get("mode") or "add"
    row = db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if row is None:
        flash("User not found.", "error")
        return redirect(url_for("admin_users"))
    if mode == "set":
        db().execute("UPDATE users SET balance = ? WHERE id = ?", (round(amount, 2), uid))
    else:
        db().execute("UPDATE users SET balance = balance + ? WHERE id = ?", (round(amount, 2), uid))
    db().commit()
    flash("Balance updated for %s." % row["username"], "ok")
    return redirect(url_for("admin_users"))


@app.route("/admin/users/<int:uid>/toggle", methods=["POST"])
def admin_user_toggle(uid):
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    row = db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if row is not None:
        new_val = 0 if row["blocked"] else 1
        db().execute("UPDATE users SET blocked = ? WHERE id = ?", (new_val, uid))
        db().commit()
        flash("%s is now %s." % (row["username"], "blocked" if new_val else "active"), "ok")
    return redirect(url_for("admin_users"))


@app.route("/admin/users/<int:uid>/delete", methods=["POST"])
def admin_user_delete(uid):
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    row = db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if row is not None:
        db().execute(
            "DELETE FROM messages WHERE order_id IN (SELECT id FROM orders WHERE user_id = ?)", (uid,))
        db().execute("DELETE FROM orders WHERE user_id = ?", (uid,))
        db().execute("DELETE FROM users WHERE id = ?", (uid,))
        db().commit()
        flash("User %s deleted." % row["username"], "ok")
    return redirect(url_for("admin_users"))


# ---- orders ----

@app.route("/admin/orders")
def admin_orders():
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    status = (request.args.get("status") or "").strip()
    q = (request.args.get("q") or "").strip()
    sql = "SELECT o.*, u.username FROM orders o LEFT JOIN users u ON u.id = o.user_id"
    where, args = [], []
    if status in ("active", "expired", "canceled"):
        where.append("o.status = ?")
        args.append(status)
    if q:
        where.append("(o.phone LIKE ? OR o.service LIKE ? OR u.username LIKE ?)")
        args += ["%%%s%%" % q] * 3
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY o.id DESC LIMIT 300"
    rows = db().execute(sql, args).fetchall()
    return admin_page("Orders", ADMIN_ORDERS_TPL, orders=rows, status=status, q=q)


@app.route("/admin/orders/<int:oid>/cancel", methods=["POST"])
def admin_order_cancel(oid):
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    order = db().execute("SELECT * FROM orders WHERE id = ?", (oid,)).fetchone()
    if order is not None and order["status"] == "active":
        db().execute("UPDATE orders SET status = 'canceled' WHERE id = ?", (oid,))
        if order["user_id"]:
            db().execute("UPDATE users SET balance = balance + ? WHERE id = ?",
                         (order["price"], order["user_id"]))
        db().commit()
        flash("Order #%d canceled and refunded." % oid, "ok")
    return redirect(url_for("admin_orders"))


@app.route("/admin/orders/<int:oid>/delete", methods=["POST"])
def admin_order_delete(oid):
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    db().execute("DELETE FROM messages WHERE order_id = ?", (oid,))
    db().execute("DELETE FROM orders WHERE id = ?", (oid,))
    db().commit()
    flash("Order #%d deleted." % oid, "ok")
    return redirect(url_for("admin_orders"))


# ---- messages ----

@app.route("/admin/messages")
def admin_messages():
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    rows = db().execute(
        "SELECT m.*, o.phone AS phone, o.service AS service FROM messages m "
        "LEFT JOIN orders o ON o.id = m.order_id ORDER BY m.id DESC LIMIT 200"
    ).fetchall()
    return admin_page("Messages", ADMIN_MESSAGES_TPL, messages=rows)


@app.route("/admin/messages/<int:mid>/delete", methods=["POST"])
def admin_message_delete(mid):
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    db().execute("DELETE FROM messages WHERE id = ?", (mid,))
    db().commit()
    return redirect(url_for("admin_messages"))


# ---- services ----

@app.route("/admin/services")
def admin_services():
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    raw, _err = ax_services(force=True)
    hidden = set(get_list_setting("hidden_services"))
    overrides = get_dict_setting("service_overrides")
    rows = []
    for sv in raw:
        slug = sv["sid"].lower()
        ov = overrides.get(slug) or {}
        meta = SERVICE_MAP.get(slug)
        rows.append(dict(
            sid=sv["sid"], slug=slug, ranges=len(sv["ranges"]),
            hidden=slug in hidden,
            name=ov.get("name") or (meta["name"] if meta else sv["sid"]),
            icon=ov.get("icon") or (meta["icon"] if meta else "📱"),
        ))
    rows.sort(key=lambda r: (-r["ranges"], r["name"].lower()))
    home_slug = (get_setting("home_service", "") or "").strip().lower()
    slugs = {r["slug"] for r in rows}
    if home_slug not in slugs:
        home_slug = rows[0]["slug"] if rows else ""
    return admin_page("Services", ADMIN_SERVICES_TPL, services=rows, home_slug=home_slug)


@app.route("/admin/services/toggle", methods=["POST"])
def admin_service_toggle():
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    slug = (request.form.get("slug") or "").strip().lower()
    hidden = get_list_setting("hidden_services")
    if slug:
        if slug in hidden:
            hidden.remove(slug)
        else:
            hidden.append(slug)
        put_setting("hidden_services", json.dumps(hidden))
        flash("Service %s is now %s." % (slug, "hidden" if slug in hidden else "visible"), "ok")
    return redirect(url_for("admin_services"))


@app.route("/admin/services/save", methods=["POST"])
def admin_service_save():
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    slug = (request.form.get("slug") or "").strip().lower()
    name = (request.form.get("name") or "").strip()
    icon = (request.form.get("icon") or "").strip()
    if slug:
        overrides = get_dict_setting("service_overrides")
        overrides[slug] = dict(name=name, icon=icon)
        put_setting("service_overrides", json.dumps(overrides))
        flash("Saved %s." % slug, "ok")
    return redirect(url_for("admin_services"))


@app.route("/admin/services/home", methods=["POST"])
def admin_service_home():
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    slug = (request.form.get("slug") or "").strip().lower()
    if slug:
        put_setting("home_service", slug)
        flash("Home page will now show the countries of: %s" % slug, "ok")
    return redirect(url_for("admin_services"))


# ---- countries ----

@app.route("/admin/countries")
def admin_countries():
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    hidden = set(get_list_setting("hidden_countries"))
    rows = []
    for c in _ALL_COUNTRIES:
        rows.append(dict(code=c["code"], name=c["name"], flag=c["flag"], dial=c["dial"],
                         hidden=c["code"] in hidden))
    rows.sort(key=lambda r: r["name"].lower())
    return admin_page("Countries", ADMIN_COUNTRIES_TPL, countries=rows)


@app.route("/admin/countries/toggle", methods=["POST"])
def admin_country_toggle():
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    code = (request.form.get("code") or "").strip().upper()
    hidden = get_list_setting("hidden_countries")
    if code:
        if code in hidden:
            hidden.remove(code)
        else:
            hidden.append(code)
        put_setting("hidden_countries", json.dumps(hidden))
        flash("Country %s is now %s." % (code, "hidden" if code in hidden else "visible"), "ok")
    return redirect(url_for("admin_countries"))


# ---- settings ----

@app.route("/admin/settings", methods=["GET", "POST"])
def admin_settings():
    if not admin_logged_in():
        return redirect(url_for("admin_login"))
    if request.method == "POST":
        action = request.form.get("action") or ""
        if action == "api_key":
            key = (request.form.get("api_key") or "").strip()
            if len(key) < 16:
                flash("That key looks too short.", "error")
            else:
                set_ax_api_key(key)
                flash("API key saved.", "ok")
        elif action == "admin":
            cur_user, cur_hash = admin_credentials()
            current = request.form.get("current_password") or ""
            if not check_password_hash(cur_hash, current):
                flash("Current password is wrong.", "error")
            else:
                new_user = (request.form.get("admin_user") or "").strip() or cur_user
                new_pass = request.form.get("new_password") or ""
                put_setting("admin_user", new_user)
                if new_pass:
                    put_setting("admin_pass_hash", generate_password_hash(new_pass))
                flash("Admin login updated.", "ok")
        elif action == "pricing":
            free = "1" if request.form.get("free_mode") else "0"
            try:
                mult = float(request.form.get("price_multiplier") or 1)
                once = float(request.form.get("fixed_price_once") or 0)
            except (TypeError, ValueError):
                flash("Prices must be numbers.", "error")
                return redirect(url_for("admin_settings"))
            if mult <= 0:
                mult = 1.0
            put_setting("free_mode", free)
            put_setting("price_multiplier", mult)
            put_setting("fixed_price_once", max(0.0, once))
            flash("Pricing saved. Free mode is %s." % ("ON" if free == "1" else "OFF"), "ok")
        elif action == "reset_visibility":
            put_setting("hidden_services", "[]")
            put_setting("hidden_countries", "[]")
            put_setting("service_overrides", "{}")
            flash("All services and countries are visible again.", "ok")
        return redirect(url_for("admin_settings"))

    key = ax_api_key()
    masked = (key[:6] + "…" + key[-4:]) if len(key) > 12 else key
    services, err = ax_services(force=True)
    admin_user, _h = admin_credentials()
    return admin_page(
        "Settings", ADMIN_SETTINGS_TPL,
        masked_key=masked,
        api_ok=(err is None and bool(services)),
        api_error=err,
        service_count=len(services),
        range_count=sum(len(x["ranges"]) for x in services),
        admin_user=admin_user,
        pricing=pricing_config(),
        hidden_services=get_list_setting("hidden_services"),
        hidden_countries=get_list_setting("hidden_countries"),
    )


@app.route("/")
def index():
    stats = dict(services=len(SERVICES), countries=len(COUNTRIES))
    services, _err = service_catalog()
    top_svc = home_service_choice(services)
    if pricing_config()["free"]:
        min_price = 0.0
    else:
        min_price = min((price_for(c, SERVICES[0]) for c in COUNTRIES), default=0.0)
    cards = widget_countries(top_svc) if top_svc else []
    return render_page(
        "OnlineSMS - online phone service for receiving virtual SMS to virtual SIM",
        HOME_TPL,
        services=SERVICES,
        countries=COUNTRIES,
        stats=stats,
        faq=FAQ,
        hero_sms=HERO_SMS,
        top_svc=top_svc,
        cards=cards,
        min_price=min_price,
    )


def _range_rows(svc):
    """Group the live ranges of a service by country — the countries with the
    most ranges are listed first."""
    rows = []
    if not svc:
        return rows
    hidden = set(get_list_setting("hidden_countries"))
    groups = {}
    for rng in svc.get("ranges") or []:
        c = country_for_range(rng)
        if c["code"] in hidden:
            continue
        g = groups.get(c["code"])
        if g is None:
            g = dict(c=c, count=0, ranges=[])
            groups[c["code"]] = g
        g["count"] += 1
        g["ranges"].append(rng)
    for g in groups.values():
        g["ranges"].sort()
        g["rids"] = [rid_from_range(x) for x in g["ranges"]]
        g["range"] = g["ranges"][0]
        g["rid"] = g["rids"][0]
        g["price"] = price_for(g["c"], svc)
        rows.append(g)
    rows.sort(key=lambda r: (-r["count"], r["c"]["name"].lower()))
    return rows


@app.route("/numbers")
def numbers():
    sid = request.args.get("service") or ""
    svc, services, err = find_service(sid)
    rows = _range_rows(svc)
    return render_page(
        "Receive SMS — %s" % (svc["name"] if svc else "Numbers"),
        NUMBERS_TPL,
        svc=svc, services=services, rows=rows,
        api_error=(err if not rows else None),
    )


@app.route("/prices")
def prices():
    sid = request.args.get("service") or "telegram"
    svc, services, err = find_service(sid)
    rows = _range_rows(svc)
    return render_page("Prices", PRICES_TPL, svc=svc, services=services, rows=rows,
                       api_error=(err if not rows else None))


@app.route("/free-numbers")
def free_numbers():
    pool, _err = free_pool_rows()
    return render_page("Free numbers", FREE_TPL, widget=free_widget_html(), pool=pool)


@app.route("/inbox")
def inbox():
    """Home page country card click: allocate a fresh number for 15 minutes
    through the provider API and open the receive page."""
    svc, _services, _err = find_service(request.args.get("service") or "")
    if svc is None:
        flash("Number service is not available right now.", "error")
        return redirect(url_for("index"))
    countries = widget_countries(svc)
    cc = (request.args.get("country") or "").strip().upper()
    cur = None
    for c in countries:
        if c["code"] == cc:
            cur = c
            break
    if cur is None:
        flash("That country is not available right now — please pick another one.", "error")
        return redirect(url_for("index") + "#try")
    user = current_user()
    oid, err = create_free_order(svc, cur, user["id"] if user is not None else None)
    if not oid:
        flash("This range is busy right now. Please pick another country.", "error")
        return redirect(url_for("index") + "#try")
    return redirect(url_for("receive", oid=oid))


@app.route("/faq")
def faq():
    return render_page("Frequently asked Questions", FAQ_TPL, faq=FAQ)


@app.route("/reviews")
def reviews():
    return render_page("Reviews", REVIEWS_TPL, reviews=REVIEWS)


@app.route("/api-docs")
def api_docs():
    base_url = request.host_url.rstrip("/")
    return render_page("API documentation", API_DOCS_TPL, base_url=base_url)


# ---------------------------- orders -------------------------------------- #

@app.route("/get-number", methods=["POST"])
def get_number():
    service = request.form.get("service", "")
    rid = (request.form.get("rid") or "").strip()
    svc, services, _err = find_service(service)
    back = url_for("numbers", service=(svc["slug"] if svc else ""))

    if svc is None:
        flash("Number service is not available right now.", "error")
        return redirect(back)

    valid_rids = {rid_from_range(r) for r in (svc.get("ranges") or [])}
    if not rid or rid not in valid_rids:
        flash("That range is no longer available — please pick another one.", "error")
        return redirect(back)

    alloc, err = ax_allocate(rid)
    if err or not alloc:
        flash("This range is busy right now. Please pick another one.", "error")
        return redirect(back)

    phone = str(alloc.get("number") or "").strip()
    api_country = str(alloc.get("country") or "").strip()
    country = COUNTRIES_BY_NAME.get(api_country.lower()) or country_for_range(rid)

    price = price_for(country, svc)

    user = current_user()
    if user is not None:
        if user["balance"] < price:
            flash("Not enough balance to order this number.", "error")
            return redirect(back)
        db().execute("UPDATE users SET balance = balance - ? WHERE id = ?", (price, user["id"]))
        db().commit()

    now = int(time.time())
    ttl = 15 * 60

    cur = db().execute(
        """INSERT INTO orders(user_id, phone, country, service, mode, days, price, status,
                              created_at, expires_at, rid, range_code, api_order_id,
                              api_country, last_otp)
           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            user["id"] if user else None,
            phone,
            country["code"],
            svc["slug"],
            "once",
            1,
            price,
            "active",
            now,
            now + ttl,
            rid,
            rid + "XXX",
            str(alloc.get("order_id") or ""),
            api_country,
            "",
        ),
    )
    db().commit()
    return redirect(url_for("receive", oid=cur.lastrowid))


@app.route("/receive/<int:oid>")
def receive(oid):
    order = db().execute("SELECT * FROM orders WHERE id = ?", (oid,)).fetchone()
    if not order:
        abort(404)

    country = country_for_order(order)
    svc = SERVICE_MAP.get(order["service"]) or dict(
        slug=order["service"], name=order["service"].title(), icon="📱", factor=1.0)
    total_seconds = 15 * 60
    extend_price = 0.0 if (order["price"] or 0) <= 0 else price_for(country, svc)
    ensure_messages(order)

    return render_page(
        "Number %s" % order["phone"],
        RECEIVE_TPL,
        order=order,
        country=country,
        svc=svc,
        total_seconds=total_seconds,
        extend_price=extend_price,
    )


@app.route("/cancel/<int:oid>", methods=["POST"])
def cancel_order(oid):
    order = db().execute("SELECT * FROM orders WHERE id = ?", (oid,)).fetchone()
    if not order:
        abort(404)
    if order["status"] == "active":
        db().execute("UPDATE orders SET status = 'canceled' WHERE id = ?", (oid,))
        if order["user_id"]:
            db().execute(
                "UPDATE users SET balance = balance + ? WHERE id = ?",
                (order["price"], order["user_id"]),
            )
        db().commit()
        flash("Number canceled and the amount was returned to your balance.", "ok")
    return redirect(url_for("receive", oid=oid))


@app.route("/extend/<int:oid>", methods=["POST"])
def extend_order(oid):
    order = db().execute("SELECT * FROM orders WHERE id = ?", (oid,)).fetchone()
    if not order:
        abort(404)

    country = country_for_order(order)
    svc = SERVICE_MAP.get(order["service"]) or dict(factor=1.0)
    price = 0.0 if (order["price"] or 0) <= 0 else price_for(country, svc)

    user = current_user()
    if user is not None:
        if user["balance"] < price:
            flash("Not enough balance to extend.", "error")
            return redirect(url_for("receive", oid=oid))
        db().execute("UPDATE users SET balance = balance - ? WHERE id = ?", (price, user["id"]))

    now = int(time.time())
    base_time = max(now, int(order["expires_at"]))
    db().execute(
        "UPDATE orders SET expires_at = ?, status = 'active' WHERE id = ?",
        (base_time + 15 * 60, oid),
    )
    db().commit()
    flash("Extended by 15 minutes.", "ok")
    return redirect(url_for("receive", oid=oid))


# ---------------------------- auth ---------------------------------------- #

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        row = db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if row is None or not check_password_hash(row["password_hash"], password):
            flash("Wrong username or password.", "error")
            return redirect(url_for("login"))
        if "blocked" in row.keys() and row["blocked"]:
            flash("This account is blocked.", "error")
            return redirect(url_for("login"))
        session["uid"] = row["id"]
        flash("Welcome back, %s!" % row["username"], "ok")
        return redirect(url_for("profile"))
    return render_page("Sign in", LOGIN_TPL)


@app.route("/register", methods=["POST", "GET"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if len(username) < 3 or len(password) < 4:
            flash("Username needs 3+ characters and password 4+ characters.", "error")
            return redirect(url_for("register"))
        try:
            db().execute(
                "INSERT INTO users(username, password_hash, balance, created_at) VALUES(?,?,?,?)",
                (username, generate_password_hash(password), 100.0, int(time.time())),
            )
            db().commit()
        except sqlite3.IntegrityError:
            flash("That username is already taken.", "error")
            return redirect(url_for("register"))
        row = db().execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
        session["uid"] = row["id"]
        flash("Account created. $100 demo balance added.", "ok")
        return redirect(url_for("profile"))
    return render_page("Sign up", REGISTER_TPL)


@app.route("/logout")
def logout():
    session.pop("uid", None)
    flash("You are logged out.", "ok")
    return redirect(url_for("index"))


@app.route("/profile")
def profile():
    user = current_user()
    if user is None:
        return redirect(url_for("login"))
    orders = db().execute(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC LIMIT 100", (user["id"],)
    ).fetchall()
    stats = dict(
        total=len(orders),
        active=sum(1 for o in orders if o["status"] == "active"),
    )
    return render_page("My account", PROFILE_TPL, user=user, orders=orders, stats=stats)


# ---------------------------- JSON API ------------------------------------- #

@app.route("/api/health")
def api_health():
    services, err = ax_services()
    return jsonify(
        status="ok" if not err else "degraded",
        provider="connected" if not err else "unavailable",
        services=len(services),
    )


@app.route("/api/countries")
def api_countries():
    return jsonify(COUNTRIES)


@app.route("/api/services")
def api_services():
    services, err = service_catalog()
    return jsonify([
        dict(sid=s["sid"], slug=s["slug"], name=s["name"], range_count=s["range_count"])
        for s in services
    ])


@app.route("/api/ranges/<svc>")
def api_ranges(svc):
    s, _all, err = find_service(svc)
    if s is None or not (s.get("ranges") or []):
        return jsonify(ok=False, error="not_found"), 404
    out = []
    for rng in s["ranges"]:
        c = country_for_range(rng)
        out.append(dict(
            range=rng, rid=rid_from_range(rng),
            country=c["name"], country_code=c["code"], flag=c["flag"],
            price=price_for(c, s),
        ))
    return jsonify(ok=True, service=s["sid"], ranges=out)


@app.route("/api/price")
def api_price():
    country = COUNTRY_MAP.get((request.args.get("country") or "US").upper()) or COUNTRIES[0]
    svc = SERVICE_MAP.get(request.args.get("service", "telegram")) or SERVICES[0]
    price = price_for(country, svc)
    return jsonify(ok=True, price=price)


@app.route("/api/get-number", methods=["POST"])
def api_get_number():
    data_in = request.get_json(silent=True) or request.form.to_dict() or {}
    service = str(data_in.get("service") or "")
    rid = str(data_in.get("rid") or "").strip()
    if not rid:
        return jsonify(ok=False, error="rid_required"), 400

    svc, _all, _err = find_service(service)
    if svc is None:
        return jsonify(ok=False, error="unknown_service"), 400

    valid_rids = {rid_from_range(r) for r in (svc.get("ranges") or [])}
    if rid not in valid_rids:
        return jsonify(ok=False, error="range_not_available"), 409

    alloc, err = ax_allocate(rid)
    if err or not alloc:
        return jsonify(ok=False, error="provider_unavailable"), 502

    phone = str(alloc.get("number") or "").strip()
    api_country = str(alloc.get("country") or "").strip()
    country = COUNTRIES_BY_NAME.get(api_country.lower()) or country_for_range(rid)

    price = price_for(country, svc)

    user = current_user()
    uid = user["id"] if user else None
    now = int(time.time())
    ttl = 15 * 60
    cur = db().execute(
        """INSERT INTO orders(user_id, phone, country, service, mode, days, price, status,
                              created_at, expires_at, rid, range_code, api_order_id,
                              api_country, last_otp)
           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (uid, phone, country["code"], svc["slug"], "once", 1, price, "active",
         now, now + ttl, rid, rid + "XXX", str(alloc.get("order_id") or ""), api_country, ""),
    )
    db().commit()
    oid = cur.lastrowid
    return jsonify(ok=True, id=oid, phone=phone, price=price, expires_at=now + ttl,
                   service=svc["sid"], country=api_country or country["name"])


@app.route("/api/order/<int:oid>")
def api_order(oid):
    order = db().execute("SELECT * FROM orders WHERE id = ?", (oid,)).fetchone()
    if order is None:
        return jsonify(ok=False, error="not_found"), 404

    ensure_messages(order)

    now = int(time.time())
    left = max(0, int(order["expires_at"]) - now)
    status = order["status"]
    if status == "active" and left == 0:
        status = "expired"

    rows = db().execute(
        "SELECT text, created_at FROM messages WHERE order_id = ? ORDER BY id", (oid,)
    ).fetchall()
    svc = SERVICE_MAP.get(order["service"])
    sender = svc["name"] if svc else order["service"].title()
    rows = [m for m in rows if message_matches_service(order["service"], sender, m["text"])]

    return jsonify(
        ok=True,
        id=order["id"],
        phone=order["phone"],
        status=status,
        seconds_left=left,
        mode=order["mode"],
        service=order["service"],
        country=order["country"],
        messages=[dict(text=m["text"], at=m["created_at"], sender=sender) for m in rows],
    )


@app.route("/api/widget/generate", methods=["POST"])
def api_widget_generate():
    data_in = request.get_json(silent=True) or request.form.to_dict() or {}
    svc, _services, _err = find_service(str(data_in.get("service") or ""))
    if svc is None:
        return jsonify(ok=False, error="Service is not available right now."), 404

    countries = widget_countries(svc)
    cc = str(data_in.get("country") or "").strip().upper()
    cur = None
    for c in countries:
        if c["code"] == cc:
            cur = c
            break
    if cur is None:
        if not countries:
            return jsonify(ok=False, error="No countries for this service."), 400
        cur = countries[0]

    item, err = allocate_free_number(svc, cur)
    if not item:
        return jsonify(ok=False, error="This range is busy right now. Please try again."), 502
    return jsonify(ok=True, number=item["number"], service=svc["slug"], country=cur["code"])


@app.route("/api/widget")
def api_widget():
    payload = widget_payload(
        service_slug=request.args.get("service"),
        country_code=request.args.get("country"),
        number=(request.args.get("number") or "").strip() or None,
        fresh=request.args.get("fresh") in ("1", "true", "yes"),
    )
    return jsonify(payload)


@app.route("/api/pool")
def api_pool():
    pool, err = ax_pool()
    if err:
        return jsonify(ok=False, error="provider_unavailable"), 502
    return jsonify(ok=True, data=pool)


@app.errorhandler(404)
def not_found(_e):
    body = """
    <div class="container" style="padding:70px 0 90px;text-align:center">
      <h1 style="font-size:46px;margin:0 0 8px">404</h1>
      <p style="color:var(--muted);margin:0 0 20px">This page does not exist.</p>
      <a class="btn btn-primary" href="/">Go to the home page</a>
    </div>
    """
    return render_page("Not found", body), 404


# --------------------------------------------------------------------------- #
#  Entrypoint
# --------------------------------------------------------------------------- #

init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
