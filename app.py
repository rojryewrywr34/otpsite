#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Onlinesim-style SMS verification website — single file Flask app.

Run:
    pip install flask
    python app.py
Then open http://127.0.0.1:5000

Pages:
    /              Home (hero + how it works + free numbers + tariffs + FAQ)
    /numbers       Choose a service / country and get a number
    /rent          Rent a number for 24h / 7d / 30d
    /prices        Price table for every country
    /free-numbers  Free public numbers with sample messages
    /receive/<id>  Number screen: phone, countdown, incoming SMS
    /api-docs      REST API documentation
    /faq           FAQ
    /reviews       Reviews
    /login /register /profile /logout
"""

import os
import time
import random
import sqlite3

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
#  Data
# --------------------------------------------------------------------------- #

COUNTRIES = [
    dict(code="US", name="United States", flag="🇺🇸", dial="+1", price=0.35, rent=12.00, stock=18240),
    dict(code="GB", name="United Kingdom", flag="🇬🇧", dial="+44", price=0.40, rent=11.00, stock=9210),
    dict(code="DE", name="Germany", flag="🇩🇪", dial="+49", price=0.45, rent=10.00, stock=8150),
    dict(code="FR", name="France", flag="🇫🇷", dial="+33", price=0.50, rent=11.00, stock=6420),
    dict(code="CA", name="Canada", flag="🇨🇦", dial="+1", price=0.30, rent=9.50, stock=5310),
    dict(code="NL", name="Netherlands", flag="🇳🇱", dial="+31", price=0.42, rent=9.80, stock=4150),
    dict(code="IT", name="Italy", flag="🇮🇹", dial="+39", price=0.48, rent=9.20, stock=3900),
    dict(code="ES", name="Spain", flag="🇪🇸", dial="+34", price=0.46, rent=9.00, stock=3720),
    dict(code="PL", name="Poland", flag="🇵🇱", dial="+48", price=0.28, rent=7.50, stock=6100),
    dict(code="UA", name="Ukraine", flag="🇺🇦", dial="+380", price=0.22, rent=6.50, stock=5400),
    dict(code="RU", name="Russia", flag="🇷🇺", dial="+7", price=0.19, rent=6.00, stock=12400),
    dict(code="KZ", name="Kazakhstan", flag="🇰🇿", dial="+7", price=0.24, rent=6.80, stock=3200),
    dict(code="TR", name="Turkey", flag="🇹🇷", dial="+90", price=0.26, rent=7.20, stock=4600),
    dict(code="IN", name="India", flag="🇮🇳", dial="+91", price=0.15, rent=5.00, stock=18500),
    dict(code="ID", name="Indonesia", flag="🇮🇩", dial="+62", price=0.17, rent=5.50, stock=9800),
    dict(code="PH", name="Philippines", flag="🇵🇭", dial="+63", price=0.18, rent=5.80, stock=7400),
    dict(code="VN", name="Vietnam", flag="🇻🇳", dial="+84", price=0.16, rent=5.40, stock=6900),
    dict(code="TH", name="Thailand", flag="🇹🇭", dial="+66", price=0.20, rent=6.20, stock=4100),
    dict(code="MY", name="Malaysia", flag="🇲🇾", dial="+60", price=0.21, rent=6.40, stock=3600),
    dict(code="BR", name="Brazil", flag="🇧🇷", dial="+55", price=0.23, rent=6.60, stock=7700),
    dict(code="MX", name="Mexico", flag="🇲🇽", dial="+52", price=0.25, rent=6.90, stock=5200),
    dict(code="AR", name="Argentina", flag="🇦🇷", dial="+54", price=0.27, rent=7.00, stock=2900),
    dict(code="AU", name="Australia", flag="🇦🇺", dial="+61", price=0.38, rent=9.60, stock=3300),
    dict(code="JP", name="Japan", flag="🇯🇵", dial="+81", price=0.44, rent=10.50, stock=2800),
    dict(code="KR", name="South Korea", flag="🇰🇷", dial="+82", price=0.42, rent=10.20, stock=2400),
    dict(code="CN", name="China", flag="🇨🇳", dial="+86", price=0.36, rent=9.40, stock=5800),
    dict(code="HK", name="Hong Kong", flag="🇭🇰", dial="+852", price=0.34, rent=9.10, stock=2100),
    dict(code="SG", name="Singapore", flag="🇸🇬", dial="+65", price=0.37, rent=9.70, stock=1900),
    dict(code="AE", name="UAE", flag="🇦🇪", dial="+971", price=0.40, rent=10.80, stock=2200),
    dict(code="SA", name="Saudi Arabia", flag="🇸🇦", dial="+966", price=0.41, rent=10.90, stock=1800),
    dict(code="EG", name="Egypt", flag="🇪🇬", dial="+20", price=0.24, rent=6.70, stock=3900),
    dict(code="NG", name="Nigeria", flag="🇳🇬", dial="+234", price=0.22, rent=6.30, stock=3100),
    dict(code="ZA", name="South Africa", flag="🇿🇦", dial="+27", price=0.26, rent=7.10, stock=2600),
    dict(code="RO", name="Romania", flag="🇷🇴", dial="+40", price=0.29, rent=7.60, stock=3500),
    dict(code="CZ", name="Czechia", flag="🇨🇿", dial="+420", price=0.31, rent=7.90, stock=2700),
    dict(code="SE", name="Sweden", flag="🇸🇪", dial="+46", price=0.39, rent=9.90, stock=2000),
    dict(code="CH", name="Switzerland", flag="🇨🇭", dial="+41", price=0.47, rent=11.50, stock=1700),
    dict(code="AT", name="Austria", flag="🇦🇹", dial="+43", price=0.43, rent=10.10, stock=1900),
    dict(code="PT", name="Portugal", flag="🇵🇹", dial="+351", price=0.35, rent=9.30, stock=2300),
    dict(code="GR", name="Greece", flag="🇬🇷", dial="+30", price=0.33, rent=8.80, stock=1600),
    dict(code="BY", name="Belarus", flag="🇧🇾", dial="+375", price=0.20, rent=6.20, stock=2800),
    dict(code="BG", name="Bulgaria", flag="🇧🇬", dial="+359", price=0.26, rent=7.00, stock=3000),
    dict(code="HR", name="Croatia", flag="🇭🇷", dial="+385", price=0.33, rent=8.60, stock=1900),
    dict(code="CY", name="Cyprus", flag="🇨🇾", dial="+357", price=0.36, rent=9.20, stock=1200),
    dict(code="DK", name="Denmark", flag="🇩🇰", dial="+45", price=0.41, rent=10.00, stock=2100),
    dict(code="EE", name="Estonia", flag="🇪🇪", dial="+372", price=0.32, rent=8.20, stock=1500),
    dict(code="FI", name="Finland", flag="🇫🇮", dial="+358", price=0.40, rent=10.30, stock=2200),
    dict(code="HU", name="Hungary", flag="🇭🇺", dial="+36", price=0.30, rent=7.80, stock=2600),
    dict(code="IE", name="Ireland", flag="🇮🇪", dial="+353", price=0.37, rent=9.40, stock=1800),
    dict(code="LV", name="Latvia", flag="🇱🇻", dial="+371", price=0.31, rent=8.00, stock=1600),
    dict(code="LT", name="Lithuania", flag="🇱🇹", dial="+370", price=0.31, rent=8.10, stock=1700),
    dict(code="MD", name="Moldova", flag="🇲🇩", dial="+373", price=0.24, rent=6.60, stock=1400),
    dict(code="NO", name="Norway", flag="🇳🇴", dial="+47", price=0.45, rent=11.00, stock=1500),
    dict(code="RS", name="Serbia", flag="🇷🇸", dial="+381", price=0.27, rent=7.10, stock=2000),
    dict(code="SK", name="Slovakia", flag="🇸🇰", dial="+421", price=0.30, rent=7.70, stock=1900),
    dict(code="SI", name="Slovenia", flag="🇸🇮", dial="+386", price=0.32, rent=8.10, stock=1300),
    dict(code="TN", name="Tunisia", flag="🇹🇳", dial="+216", price=0.24, rent=6.50, stock=2100),
    dict(code="JO", name="Jordan", flag="🇯🇴", dial="+962", price=0.33, rent=8.40, stock=1400),
    dict(code="PK", name="Pakistan", flag="🇵🇰", dial="+92", price=0.16, rent=5.30, stock=8900),
    dict(code="BD", name="Bangladesh", flag="🇧🇩", dial="+880", price=0.15, rent=5.10, stock=7600),
    dict(code="LK", name="Sri Lanka", flag="🇱🇰", dial="+94", price=0.19, rent=5.90, stock=2300),
    dict(code="NP", name="Nepal", flag="🇳🇵", dial="+977", price=0.20, rent=6.10, stock=1800),
    dict(code="UZ", name="Uzbekistan", flag="🇺🇿", dial="+998", price=0.23, rent=6.40, stock=2900),
    dict(code="KE", name="Kenya", flag="🇰🇪", dial="+254", price=0.21, rent=6.20, stock=3400),
    dict(code="GH", name="Ghana", flag="🇬🇭", dial="+233", price=0.23, rent=6.70, stock=2500),
    dict(code="MA", name="Morocco", flag="🇲🇦", dial="+212", price=0.27, rent=7.30, stock=3300),
    dict(code="DZ", name="Algeria", flag="🇩🇿", dial="+213", price=0.25, rent=6.90, stock=2800),
    dict(code="IQ", name="Iraq", flag="🇮🇶", dial="+964", price=0.30, rent=7.60, stock=1900),
    dict(code="LB", name="Lebanon", flag="🇱🇧", dial="+961", price=0.34, rent=8.50, stock=1100),
    dict(code="ET", name="Ethiopia", flag="🇪🇹", dial="+251", price=0.22, rent=6.00, stock=1700),
    dict(code="TZ", name="Tanzania", flag="🇹🇿", dial="+255", price=0.22, rent=6.10, stock=1600),
    dict(code="UG", name="Uganda", flag="🇺🇬", dial="+256", price=0.23, rent=6.30, stock=1500),
    dict(code="CL", name="Chile", flag="🇨🇱", dial="+56", price=0.26, rent=7.20, stock=2900),
    dict(code="CO", name="Colombia", flag="🇨🇴", dial="+57", price=0.24, rent=6.80, stock=4200),
    dict(code="PE", name="Peru", flag="🇵🇪", dial="+51", price=0.25, rent=6.90, stock=2700),
    dict(code="EC", name="Ecuador", flag="🇪🇨", dial="+593", price=0.24, rent=6.70, stock=1900),
    dict(code="CR", name="Costa Rica", flag="🇨🇷", dial="+506", price=0.36, rent=9.00, stock=1100),
    dict(code="PA", name="Panama", flag="🇵🇦", dial="+507", price=0.34, rent=8.70, stock=900),
    dict(code="PR", name="Puerto Rico", flag="🇵🇷", dial="+1", price=0.38, rent=9.60, stock=800),
    dict(code="BA", name="Bosnia", flag="🇧🇦", dial="+387", price=0.28, rent=7.20, stock=1200),
    dict(code="GE", name="Georgia", flag="🇬🇪", dial="+995", price=0.27, rent=7.00, stock=1400),
    dict(code="AM", name="Armenia", flag="🇦🇲", dial="+374", price=0.25, rent=6.60, stock=1100),
    dict(code="AZ", name="Azerbaijan", flag="🇦🇿", dial="+994", price=0.28, rent=7.10, stock=1500),
    dict(code="KG", name="Kyrgyzstan", flag="🇰🇬", dial="+996", price=0.25, rent=6.50, stock=900),
    dict(code="MN", name="Mongolia", flag="🇲🇳", dial="+976", price=0.30, rent=7.50, stock=700),
    dict(code="KH", name="Cambodia", flag="🇰🇭", dial="+855", price=0.24, rent=6.40, stock=1300),
    dict(code="MM", name="Myanmar", flag="🇲🇲", dial="+95", price=0.22, rent=6.20, stock=1200),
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
    ("Will someone access my number when I stop renting it?",
     "Once your rental period ends the number is returned to the pool and may be assigned to "
     "another user. Messages that arrived during your rental stay available while the order is "
     "active — after that they are removed."),
    ("What is a short-rent mobile number (to receive messages from one website)?",
     "A short-rent number is a one-time number that works for 15 minutes and accepts messages from "
     "the single service you selected when ordering. It is the cheapest option and is meant for a "
     "single registration."),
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
    ("Mei L.", "Singapore", 4, "Rented a number for a week, SMS from several services arrived on the same number. Handy."),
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
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS messages(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    text TEXT NOT NULL,
    created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_messages_order ON messages(order_id);
"""


# --------------------------------------------------------------------------- #
#  Database helpers
# --------------------------------------------------------------------------- #

def init_db():
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA)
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


def current_user():
    uid = session.get("uid")
    if not uid:
        return None
    return db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()


# --------------------------------------------------------------------------- #
#  Business logic helpers
# --------------------------------------------------------------------------- #

def price_for(country, service, mode="once"):
    if mode == "rent":
        return round(float(country["rent"]), 2)
    return round(float(country["price"]) * float(service["factor"]), 2)


def make_number(country):
    code = country["code"]
    if code in ("US", "CA"):
        return "+1 (%03d) %03d-%04d" % (
            random.randint(200, 989), random.randint(200, 989), random.randint(1000, 9999)
        )
    dial = country["dial"]
    return "%s %03d %03d %04d" % (
        dial, random.randint(100, 999), random.randint(100, 999), random.randint(1000, 9999)
    )


def sms_text(service_name, code):
    return random.choice(SMS_TEMPLATES).format(name=service_name, code=code)


def _add_sms(order_id, service_name):
    code = "%06d" % random.randint(0, 999999)
    text = sms_text(service_name, code)
    db().execute(
        "INSERT INTO messages(order_id, text, created_at) VALUES(?,?,?)",
        (order_id, text, int(time.time())),
    )
    db().commit()


def ensure_messages(order):
    """Simulate an incoming verification SMS (delayed a few seconds)."""
    now = int(time.time())
    row = db().execute(
        "SELECT COUNT(*) AS c, COALESCE(MAX(created_at), 0) AS last FROM messages WHERE order_id = ?",
        (order["id"],),
    ).fetchone()
    svc = SERVICE_MAP.get(order["service"], dict(name=order["service"].title()))

    if row["c"] == 0:
        delay = 8 if order["mode"] == "once" else 6
        if now >= order["created_at"] + delay and order["status"] == "active":
            _add_sms(order["id"], svc["name"])
        return

    if order["mode"] == "rent" and order["status"] == "active" and row["c"] < 8:
        if now >= row["last"] + 25:
            _add_sms(order["id"], svc["name"])


def order_seconds_left(order):
    return int(order["expires_at"] - time.time())


def free_widget_json():
    """Shape the free-numbers data for the client-side widget."""
    out = []
    for f in FREE_NUMBERS:
        out.append(dict(
            slug=f["slug"], name=f["name"], flag=f["flag"], dial=f["dial"],
            numbers=[dict(
                number=n["number"], service=n["service"],
                msgs=[dict(sender=m[0], text=m[1], when=m[2]) for m in n["msgs"]],
            ) for n in f["numbers"]],
        ))
    return out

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
.fw-num .svc{font-size:12px;color:var(--g400)}
.fw-messages{padding:6px 16px 16px;overflow-y:auto}
.fw-msg{border:1px solid var(--line-soft);border-radius:12px;padding:12px 14px;margin-bottom:10px;background:var(--card)}
.fw-msg .sender{font-size:11px;font-weight:700;letter-spacing:.4px;text-transform:uppercase;color:var(--brand-600)}
.fw-msg .text{font-size:14px;margin-top:4px;color:var(--g800);word-break:break-word}
.fw-msg .when{font-size:12px;color:var(--g400);margin-top:6px}
.fw-empty{padding:28px 10px;text-align:center;color:var(--g400);font-size:14px}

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

/* receive */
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

// -------- free numbers widget --------
function initFreeWidget(data){
  var cEl = document.getElementById('fwCountries');
  var nEl = document.getElementById('fwNumbers');
  var mEl = document.getElementById('fwMessages');
  var sEl = document.getElementById('fwSearch');
  if (!cEl || !nEl || !mEl) return;
  var active = null, activeNum = null;

  function esc(s){ return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }

  function messages(num){
    if (!num || !num.msgs || !num.msgs.length){
      mEl.innerHTML = '<div class="fw-empty">No messages for this number yet</div>';
      return;
    }
    mEl.innerHTML = num.msgs.map(function(m){
      return '<div class="fw-msg"><div class="sender">'+esc(m.sender)+'</div>'+
             '<div class="text">'+esc(m.text)+'</div>'+
             '<div class="when">'+esc(m.when)+'</div></div>';
    }).join('');
  }

  function numbers(country){
    active = country;
    if (!country.numbers.length){
      nEl.innerHTML = '<div class="fw-empty">No free numbers right now</div>';
      mEl.innerHTML = '';
      return;
    }
    nEl.innerHTML = country.numbers.map(function(n, i){
      return '<button type="button" class="fw-num" data-i="'+i+'">'+
        '<span class="num">'+esc(n.number)+'</span>'+
        '<span class="svc">'+esc(n.service)+'</span></button>';
    }).join('');
    nEl.querySelectorAll('.fw-num').forEach(function(b){
      b.addEventListener('click', function(){
        nEl.querySelectorAll('.fw-num').forEach(function(x){ x.classList.remove('active'); });
        b.classList.add('active');
        messages(country.numbers[+b.dataset.i]);
      });
    });
    messages(country.numbers[0]);
    nEl.querySelectorAll('.fw-num')[0].classList.add('active');
  }

  function renderCountries(list){
    cEl.innerHTML = list.map(function(c){
      return '<button type="button" class="fw-country" data-slug="'+esc(c.slug)+'">'+
        '<span class="flag">'+c.flag+'</span>'+
        '<span class="cname">'+esc(c.name)+'</span>'+
        '<span class="dial">'+esc(c.dial)+'</span></button>';
    }).join('');
    cEl.querySelectorAll('.fw-country').forEach(function(b){
      b.addEventListener('click', function(){
        cEl.querySelectorAll('.fw-country').forEach(function(x){ x.classList.remove('active'); });
        b.classList.add('active');
        var c = data.filter(function(x){ return x.slug===b.dataset.slug; })[0];
        if (c) numbers(c);
      });
    });
  }

  renderCountries(data);
  if (sEl){
    sEl.addEventListener('input', function(){
      var q = sEl.value.trim().toLowerCase();
      renderCountries(data.filter(function(c){
        return c.name.toLowerCase().indexOf(q) >= 0 || c.dial.indexOf(q) >= 0;
      }));
    });
  }
  if (data.length) numbers(data[0]);
  var first = cEl.querySelector('.fw-country'); if (first) first.classList.add('active');
}
"""

LOGO = r"""<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 145 30"><path fill="#1890ff" d="M39.56 24.684h3.883v-8.19c0-1.862 1.103-3.139 2.845-3.139s2.62 1.064 2.62 2.926v8.403h3.882v-9.201c0-3.337-1.782-5.345-4.92-5.345-2.154 0-3.616.997-4.347 2.633h-.08v-2.34H39.56zm15.782 0h3.883V5.497h-3.883zm8.523-16.088c1.17 0 2.074-.918 2.074-2.021 0-1.104-.904-2.021-2.074-2.021s-2.074.917-2.074 2.02c0 1.104.904 2.022 2.074 2.022m-1.941 16.087h3.882V10.43h-3.882zm6.488.001h3.882v-8.19c0-1.862 1.104-3.139 2.846-3.139s2.619 1.064 2.619 2.926v8.403h3.882v-9.201c0-3.337-1.781-5.345-4.919-5.345-2.154 0-3.616.997-4.348 2.633h-.08v-2.34h-3.882zm22.178.292c4.068 0 6.036-2.407 6.474-4.507l.04-.146h-3.563l-.026.08c-.28.797-1.25 1.675-2.846 1.675-1.98 0-3.217-1.33-3.257-3.604h9.812v-1.196c0-4.308-2.62-7.14-6.794-7.14-4.175 0-6.847 2.898-6.847 7.432v.014c0 4.56 2.645 7.392 7.006 7.392m-.094-11.94c1.61 0 2.766 1.024 3.005 2.992h-6.05c.253-1.928 1.45-2.992 3.045-2.992m16.076 11.98c4.84 0 7.738-2.34 7.738-6.023v-.013c0-3.019-1.808-4.654-5.824-5.452l-2.034-.412c-2.207-.439-3.191-1.143-3.191-2.353v-.014c0-1.369 1.237-2.313 3.298-2.326 1.981 0 3.363.917 3.563 2.42l.013.16h3.789l-.013-.254c-.186-3.363-2.912-5.584-7.352-5.584-4.255 0-7.313 2.314-7.313 5.824v.013c0 2.885 1.915 4.693 5.704 5.451l2.021.4c2.38.491 3.324 1.143 3.324 2.446v.013c0 1.462-1.396 2.433-3.617 2.433-2.194 0-3.776-.93-4.028-2.42l-.027-.146h-3.79l.014.213c.226 3.536 3.164 5.624 7.725 5.624m11.886-16.42c1.17 0 2.074-.918 2.074-2.021 0-1.104-.904-2.021-2.074-2.021s-2.074.917-2.074 2.02c0 1.104.904 2.022 2.074 2.022m-1.941 16.087h3.882V10.43h-3.882zm6.488.001h3.883V16.08c0-1.609.997-2.726 2.473-2.726 1.436 0 2.3.905 2.3 2.434v8.894h3.736v-8.668c0-1.583.971-2.66 2.446-2.66 1.503 0 2.327.905 2.327 2.553v8.776h3.883v-9.746c0-2.872-1.875-4.8-4.667-4.8-2.088 0-3.789 1.143-4.428 2.938h-.079c-.479-1.874-1.928-2.938-3.923-2.938-1.914 0-3.403 1.064-3.988 2.686h-.08V10.43h-3.883zm-100.671.086a11.15 11.15 0 0 1-5.71-9.737 11.15 11.15 0 0 1 5.71-9.736H10.427C5.05 5.297.69 9.656.69 15.033s4.36 9.737 9.737 9.737z"></path><path stroke="#1890ff" stroke-width="3.895" d="M35.565 15.033a7.79 7.79 0 1 1-15.578 0 7.79 7.79 0 0 1 15.578 0Z"></path></svg>"""

BASE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }} — Onlinesim</title>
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
  <a href="/rent">Rent a number</a>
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
            <li><a href="/faq">support@onlinesim.io</a></li>
            <li><a href="/api-docs">API Documentation</a></li>
          </ul>
        </div>
        <div>
          <h5>OnlineSIM</h5>
          <ul>
            <li><a href="/">Receive SMS</a></li>
            <li><a href="/prices">Prices</a></li>
            <li><a href="/reviews">Reviews</a></li>
            <li><a href="/free-numbers">Free numbers</a></li>
            <li><a href="/rent">Rent a number</a></li>
          </ul>
        </div>
        <div>
          <h5>Partnership</h5>
          <ul>
            <li><a href="/api-docs">Integration with OnlineSim</a></li>
            <li><a href="/faq">Referral program</a></li>
            <li><a href="/faq">Terms and conditions</a></li>
            <li><a href="/faq">Privacy policy</a></li>
            <li><a href="/faq">Refund policy</a></li>
          </ul>
        </div>
      </div>
    </div>
    <div class="footer-bottom">
      <span>&copy; {{ year }} Onlinesim. All rights reserved.</span>
      <span><a href="/faq">Terms and conditions</a> &middot; <a href="/faq">Privacy policy</a> &middot; <a href="/faq">Refund policy</a></span>
    </div>
  </div>
</footer>
</body>
</html>"""

# --------------------------------------------------------------------------- #
#  Templates
# --------------------------------------------------------------------------- #

WIDGET_TPL = r"""
<div class="fw-wrap">
  <div class="fw-tip"><span>Choose the country</span></div>
  <aside class="fw-col">
    <div class="fw-search"><input type="text" id="fwSearch" placeholder="Enter country" aria-label="Enter country"></div>
    <div class="fw-list" id="fwCountries"></div>
  </aside>
  <div class="fw-col">
    <div class="fw-col-label">Free numbers</div>
    <div class="fw-list" id="fwNumbers"><div class="fw-empty">Choose a country</div></div>
  </div>
  <div class="fw-col">
    <div class="fw-col-label">Messages</div>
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
    <h2 class="sec-title" id="try">Try our free virtual numbers</h2>
    {{ widget|safe }}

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
    <h2 class="sec-title">Tariffs for temporary virtual numbers for receiving SMS-messages and SMS-activation</h2>
    <p class="tariff-sub" style="text-align:center">To see exact prices, please select your country.</p>
    <div class="tariff-select-row">
      <a class="country-select" href="/prices">
        <span>🌍</span><span class="lbl">{{ countries|length }} countries</span><span style="color:var(--g500)">▾</span>
      </a>
    </div>
    <div class="tariff-grid">
      <div class="tariff-card">
        <span class="tariff-tag">One-time SMS</span>
        <h3>15-minute Number</h3>
        <p class="tariff-desc">Receive unlimited SMS from one service for 15 minutes</p>
        <div class="tariff-price-box">
          <span class="tariff-price">${{ '%.2f'|format(min_price) }}</span>
          <span class="tariff-price-label">from / number</span>
        </div>
        <ul class="check-list">
          <li><span class="tick">✓</span><span>More than 20 million numbers</span></li>
          <li><span class="tick">✓</span><span>{{ countries|length }} countries available</span></li>
          <li><span class="tick">✓</span><span>Ideal for single use</span></li>
        </ul>
        <a class="btn btn-primary btn-block" href="/numbers">Get a number</a>
      </div>
      <div class="tariff-card">
        <span class="tariff-tag">Long-term Use</span>
        <h3>Rent a Number</h3>
        <p class="tariff-desc">Receive SMS for any service</p>
        <div class="tariff-price-box">
          <span class="tariff-price">${{ '%.2f'|format(min_rent) }}</span>
          <span class="tariff-price-label">from / day</span>
        </div>
        <ul class="check-list">
          <li><span class="tick">✓</span><span>Extend your rental anytime</span></li>
          <li><span class="tick">✓</span><span>Receive unlimited SMS</span></li>
          <li><span class="tick">✓</span><span>Ideal for long-term use</span></li>
        </ul>
        <a class="btn btn-outline btn-block" href="/rent">Rent a Number</a>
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
  <p>Pick a service and a country — the number is delivered instantly and the code arrives on the number screen.</p>
</div>
<div class="container page-body">
  <div class="chips">
    {% for s in services %}
    <a class="chip {{ 'active' if s.slug == svc.slug else '' }}" href="/numbers?service={{ s.slug }}">{{ s.icon }} {{ s.name }}</a>
    {% endfor %}
  </div>
  <div class="country-grid">
    {% for r in rows %}
    <div class="ccard">
      <div class="cc-top">
        <span class="cc-flag">{{ r.c.flag }}</span>
        <div>
          <div class="cc-name">{{ r.c.name }}</div>
          <div class="cc-meta">{{ r.c.stock }} numbers in stock</div>
        </div>
      </div>
      <div class="cc-price">${{ '%.2f'|format(r.price) }} <small>15-min number</small></div>
      <div class="cc-actions">
        <form method="post" action="/get-number">
          <input type="hidden" name="service" value="{{ svc.slug }}">
          <input type="hidden" name="country" value="{{ r.c.code }}">
          <input type="hidden" name="mode" value="once">
          <button class="btn btn-primary btn-sm" type="submit">Get number</button>
        </form>
        <a class="btn btn-outline btn-sm" href="/rent?service={{ svc.slug }}">Rent</a>
      </div>
    </div>
    {% endfor %}
  </div>
</div>
"""


RENT_TPL = r"""
<div class="container page-head">
  <h1>Rent a Number</h1>
  <p>Long-term numbers for SMS from any service. Extend at any time while the rental is active.</p>
</div>
<div class="container page-body">
  <div class="country-grid">
    {% for r in rows %}
    <div class="ccard">
      <div class="cc-top">
        <span class="cc-flag">{{ r.c.flag }}</span>
        <div>
          <div class="cc-name">{{ r.c.name }}</div>
          <div class="cc-meta">{{ r.c.stock }} numbers in stock</div>
        </div>
      </div>
      <div class="cc-price">${{ '%.2f'|format(r.rent) }} <small>per day</small></div>
      <form method="post" action="/get-number">
        <input type="hidden" name="country" value="{{ r.c.code }}">
        <input type="hidden" name="service" value="telegram">
        <input type="hidden" name="mode" value="rent">
        <div class="field" style="margin-bottom:8px">
          <select class="input" name="days">
            <option value="1">1 day</option>
            <option value="7">7 days</option>
            <option value="30">30 days</option>
          </select>
        </div>
        <button class="btn btn-primary btn-sm btn-block" type="submit">Rent a number</button>
      </form>
    </div>
    {% endfor %}
  </div>
</div>
"""


PRICES_TPL = r"""
<div class="container page-head">
  <h1>Prices</h1>
  <p>Prices for a 15-minute number and for renting a number per day, in USD.</p>
</div>
<div class="container page-body">
  <div class="chips">
    {% for s in services %}
    <a class="chip {{ 'active' if s.slug == svc.slug else '' }}" href="/prices?service={{ s.slug }}">{{ s.icon }} {{ s.name }}</a>
    {% endfor %}
  </div>
  <div class="table-wrap">
    <table>
      <thead>
        <tr><th>Country</th><th>In stock</th><th>15-min number</th><th>Rent / day</th><th></th></tr>
      </thead>
      <tbody>
        {% for r in rows %}
        <tr>
          <td>{{ r.c.flag }} {{ r.c.name }}</td>
          <td class="num">{{ r.c.stock }}</td>
          <td class="num price-cell">${{ '%.2f'|format(r.price) }}</td>
          <td class="num">${{ '%.2f'|format(r.rent) }}</td>
          <td>
            <form method="post" action="/get-number" style="display:inline">
              <input type="hidden" name="service" value="{{ svc.slug }}">
              <input type="hidden" name="country" value="{{ r.c.code }}">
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
        <div class="cc-meta" style="margin-bottom:6px">{{ svc.icon }} {{ svc.name }} · {{ country.flag }} {{ country.name }} · {{ 'Rent' if order['mode'] == 'rent' else '15-minute number' }}</div>
        <div class="phone-row">
          <span class="phone" id="phone">{{ order['phone'] }}</span>
          <button class="btn btn-outline btn-sm" type="button" id="copyBtn">Copy</button>
        </div>
        <div class="timer-row">
          <span>Expires in <span class="timer-val" id="timer">--:--</span></span>
          <div class="bar"><i id="bar"></i></div>
        </div>
        <div class="recv-actions">
          <form method="post" action="/cancel/{{ order['id'] }}">
            <button class="btn btn-outline btn-sm" type="submit">Cancel number</button>
          </form>
          <form method="post" action="/extend/{{ order['id'] }}">
            <button class="btn btn-outline btn-sm" type="submit">Extend +15 min · ${{ '%.2f'|format(extend_price) }}</button>
          </form>
        </div>
      </div>

      <div class="panel" style="margin-top:16px">
        <h3>How to use it</h3>
        <p>Open {{ svc.name }}, enter the number above in the phone field and request a code. The message appears on this page automatically — usually within 5–20 seconds.</p>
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

  document.getElementById('copyBtn').addEventListener('click', function(){
    copyText(phone, this);
  });

  function render(list){
    if (!list.length) return;
    var empty = document.getElementById('empty');
    if (empty) empty.remove();
    msgsEl.innerHTML = list.map(function(m){
      var safe = m.text.replace(/</g, '&lt;');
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
          msgsEl.insertAdjacentHTML('beforeend', '<div class="empty">This number is ' + d.status + '.</div>');
        }
      }
    }).catch(function(){});
  }

  poll();
  setInterval(poll, 2000);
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
    <p>List the services you can receive SMS for, with their price factor.</p>
<pre>curl {{ base_url }}/api/services</pre>
  </div>

  <div class="doc-sec">
    <h3><span class="endpoint get">GET</span> /api/countries</h3>
    <p>List all countries: code, name, dial prefix, 15-minute price, rent price per day and stock.</p>
<pre>curl {{ base_url }}/api/countries</pre>
  </div>

  <div class="doc-sec">
    <h3><span class="endpoint get">GET</span> /api/price</h3>
    <p>Get the price for one country and service.</p>
    <table>
      <thead><tr><th>Parameter</th><th>Type</th><th>Description</th></tr></thead>
      <tbody>
        <tr><td>country</td><td>string</td><td>ISO country code, for example <code>US</code></td></tr>
        <tr><td>service</td><td>string</td><td>Service slug, for example <code>telegram</code></td></tr>
        <tr><td>mode</td><td>string</td><td><code>once</code> (15-minute number) or <code>rent</code></td></tr>
      </tbody>
    </table>
<pre>curl "{{ base_url }}/api/price?country=US&amp;service=telegram&amp;mode=once"
{"ok": true, "price": 0.35}</pre>
  </div>

  <div class="doc-sec">
    <h3><span class="endpoint post">POST</span> /api/get-number</h3>
    <p>Order a number. Returns the order id, the phone number and the expiry timestamp.</p>
<pre>curl -X POST {{ base_url }}/api/get-number \
  -H "Content-Type: application/json" \
  -d '{"country":"US","service":"telegram","mode":"once"}'

{"ok": true, "id": 12, "phone": "+1 (415) 555-0142", "price": 0.35, "expires_at": 1766000000}</pre>
    <p>For a rented number add <code>"mode":"rent"</code> and <code>"days":7</code>.</p>
  </div>

  <div class="doc-sec">
    <h3><span class="endpoint get">GET</span> /api/order/&lt;id&gt;</h3>
    <p>Read the order status, the seconds left and the list of received messages.</p>
<pre>curl {{ base_url }}/api/order/12

{"ok": true, "id": 12, "phone": "+1 (415) 555-0142", "status": "active",
 "seconds_left": 812, "messages": [{"text": "Telegram: Your code is 482913...", "sender": "Telegram"}]}</pre>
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
  <p>What people say about Onlinesim — temporary numbers for receiving SMS.</p>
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
    <p class="sub">Log in to your Onlinesim account.</p>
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
          <tr><th>#</th><th>Number</th><th>Service</th><th>Country</th><th>Type</th><th>Price</th><th>Status</th><th></th></tr>
        </thead>
        <tbody>
          {% for o in orders %}
          <tr>
            <td class="num">{{ o['id'] }}</td>
            <td>{{ o['phone'] }}</td>
            <td>{{ o['service'] }}</td>
            <td>{{ o['country'] }}</td>
            <td>{{ 'Rent' if o['mode'] == 'rent' else '15-min' }}</td>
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

@app.context_processor
def inject_globals():
    return dict(year=time.strftime("%Y"))


def free_widget_html():
    return render_template_string(WIDGET_TPL, fw=free_widget_json())


def render_page(title, body_tpl, **ctx):
    user = ctx.pop("user", None) or current_user()
    base = dict(title=title, user=user, active=request.path, logo=LOGO)
    merged = dict(base)
    merged.update(ctx)
    body = render_template_string(body_tpl, **merged)
    return render_template_string(BASE, body=body, css=CSS, js=JS, **base)


# --------------------------------------------------------------------------- #
#  Routes
# --------------------------------------------------------------------------- #

@app.route("/")
def index():
    stats = dict(services=len(SERVICES), countries=len(COUNTRIES))
    min_price = min(c["price"] for c in COUNTRIES)
    min_rent = min(c["rent"] for c in COUNTRIES)
    return render_page(
        "Onlinesim - online phone service for receiving virtual SMS to virtual SIM",
        HOME_TPL,
        services=SERVICES,
        countries=COUNTRIES,
        stats=stats,
        faq=FAQ,
        hero_sms=HERO_SMS,
        widget=free_widget_html(),
        min_price=min_price,
        min_rent=min_rent,
    )


@app.route("/numbers")
def numbers():
    slug = request.args.get("service", "telegram")
    svc = SERVICE_MAP.get(slug, SERVICES[0])
    rows = [
        dict(c=c, price=price_for(c, svc, "once"), rent=price_for(c, svc, "rent"))
        for c in COUNTRIES
    ]
    return render_page(
        "Receive SMS — %s" % svc["name"], NUMBERS_TPL, svc=svc, services=SERVICES, rows=rows
    )


@app.route("/rent")
def rent():
    rows = [dict(c=c, rent=price_for(c, dict(factor=1.0), "rent")) for c in COUNTRIES]
    return render_page("Rent a Number", RENT_TPL, rows=rows)


@app.route("/prices")
def prices():
    slug = request.args.get("service", "telegram")
    svc = SERVICE_MAP.get(slug, SERVICES[0])
    rows = [
        dict(c=c, price=price_for(c, svc, "once"), rent=price_for(c, svc, "rent"))
        for c in COUNTRIES
    ]
    return render_page("Prices", PRICES_TPL, svc=svc, services=SERVICES, rows=rows)


@app.route("/free-numbers")
def free_numbers():
    return render_page("Free numbers", FREE_TPL, widget=free_widget_html())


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
    service = request.form.get("service", "telegram")
    country_code = (request.form.get("country") or "US").upper()
    mode = request.form.get("mode", "once")
    if mode not in ("once", "rent"):
        mode = "once"
    try:
        days = max(1, min(30, int(request.form.get("days", 1))))
    except (TypeError, ValueError):
        days = 1

    country = COUNTRY_MAP.get(country_code) or COUNTRIES[0]
    svc = SERVICE_MAP.get(service) or SERVICES[0]

    price = price_for(country, svc, mode)
    if mode == "rent":
        price = round(price * days, 2)

    user = current_user()
    if user is not None:
        if user["balance"] < price:
            flash("Not enough balance to order this number.", "error")
            return redirect(request.referrer or url_for("numbers"))
        db().execute("UPDATE users SET balance = balance - ? WHERE id = ?", (price, user["id"]))
        db().commit()

    now = int(time.time())
    ttl = 15 * 60 if mode == "once" else days * 24 * 3600

    cur = db().execute(
        """INSERT INTO orders(user_id, phone, country, service, mode, days, price, status, created_at, expires_at)
           VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (
            user["id"] if user else None,
            make_number(country),
            country["code"],
            svc["slug"],
            mode,
            days,
            price,
            "active",
            now,
            now + ttl,
        ),
    )
    db().commit()
    order_id = cur.lastrowid
    return redirect(url_for("receive", oid=order_id))


@app.route("/receive/<int:oid>")
def receive(oid):
    order = db().execute("SELECT * FROM orders WHERE id = ?", (oid,)).fetchone()
    if not order:
        abort(404)

    country = COUNTRY_MAP.get(order["country"]) or COUNTRIES[0]
    svc = SERVICE_MAP.get(order["service"]) or dict(slug=order["service"], name=order["service"].title(), icon="📱")
    total_seconds = 15 * 60 if order["mode"] == "once" else order["days"] * 24 * 3600
    extend_price = price_for(country, svc, "once")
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

    country = COUNTRY_MAP.get(order["country"]) or COUNTRIES[0]
    svc = SERVICE_MAP.get(order["service"]) or dict(factor=1.0)
    price = price_for(country, svc, "once")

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

@app.route("/api/countries")
def api_countries():
    return jsonify(COUNTRIES)


@app.route("/api/services")
def api_services():
    return jsonify([dict(slug=s["slug"], name=s["name"], factor=s["factor"]) for s in SERVICES])


@app.route("/api/price")
def api_price():
    country = COUNTRY_MAP.get((request.args.get("country") or "US").upper()) or COUNTRIES[0]
    svc = SERVICE_MAP.get(request.args.get("service", "telegram")) or SERVICES[0]
    mode = request.args.get("mode", "once")
    price = price_for(country, svc, "rent" if mode == "rent" else "once")
    return jsonify(ok=True, price=price)


@app.route("/api/get-number", methods=["POST"])
def api_get_number():
    data = request.get_json(silent=True) or request.form.to_dict() or {}
    service = data.get("service", "telegram")
    country_code = (data.get("country") or "US").upper()
    mode = data.get("mode", "once")
    if mode not in ("once", "rent"):
        mode = "once"
    try:
        days = max(1, min(30, int(data.get("days", 1))))
    except (TypeError, ValueError):
        days = 1

    country = COUNTRY_MAP.get(country_code)
    svc = SERVICE_MAP.get(service)
    if country is None:
        return jsonify(ok=False, error="unknown_country"), 400
    if svc is None:
        return jsonify(ok=False, error="unknown_service"), 400

    price = price_for(country, svc, mode)
    if mode == "rent":
        price = round(price * days, 2)

    user = current_user()
    uid = user["id"] if user else None

    now = int(time.time())
    ttl = 15 * 60 if mode == "once" else days * 24 * 3600
    cur = db().execute(
        """INSERT INTO orders(user_id, phone, country, service, mode, days, price, status, created_at, expires_at)
           VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (uid, make_number(country), country["code"], svc["slug"], mode, days, price, "active", now, now + ttl),
    )
    db().commit()
    oid = cur.lastrowid
    phone = db().execute("SELECT phone FROM orders WHERE id = ?", (oid,)).fetchone()["phone"]
    return jsonify(ok=True, id=oid, phone=phone, price=price, expires_at=now + ttl)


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
