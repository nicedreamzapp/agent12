"""Business-day suite ROUND 2 (race 2026-12-08, harder): 16 jobs from a day at Divine Tribe (ineedhemp.com).

Round 1 hit its ceiling (all three models 100% on tools + vision). Round 2 gets its difficulty from real-work size and
messiness, not trick wording:

  tools   8 long jobs (10-30 tool calls) in one bigger mock world: a 40-email inbox worked end to end by policy, carrier
          reconciliation with swapped/voided/returned tracking, a 3-supplier reorder with case packs, lead times and a
          budget, an end-of-day shipping run with bad addresses and a hold list, a tiered wholesale invoice with a partial
          backorder, a site-wide price change that must skip bundles/sale/discontinued, a to-do list where a later
          message changes earlier ones, and a supplier-delay SMS blast with opt-outs and dedupe. Graded by checklists over
          the end state. Every tool is a mock: nothing can reach a real mailbox, phone, store, carrier or site.
  vision  3 harder images: a multi-item packing-table photo vs a pick list, a dense 18-line supplier invoice with one
          arithmetic error, and a before/after product-page screenshot diff.
  taste   5 writing jobs: hard code checks (facts, limits, banned words) here, the blind judge decides most of the score
          (judge.py --suite biz2 weights it 0.3 code + 0.7 judge).

Same interface as suite_biz: build(outdir) -> tasks; grade(task, answer, env) -> (0..1, note); make_env(task);
run_tool(env, name, args); TOOLS; plus end_state(env) for race.py's raw log.
"""
from __future__ import annotations

import copy
import json
import math
import random
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_biz as B1  # noqa: E402  (shared constants and image helpers only; round 1 is not changed)

CATS = ["tools", "vision", "taste"]
BLOG_WIRE, BLOG_CLEAN = B1.BLOG_WIRE, B1.BLOG_CLEAN
BANNED = B1.BANNED + ["junk", "your own fault", "misuse", "abuse"]
HEALTH, PROFANE = B1.HEALTH, B1.PROFANE
JUDGE_WEIGHT = 0.7  # judge.py --suite biz2: final taste score = 0.3 code + 0.7 judge
TODAY = "2026-12-08"
MULTI4 = ("\n\nEnd your reply with one final line in exactly this form, answers in the order asked, separated by "
          "semicolons:\nANSWER: <answer 1>; <answer 2>; <answer 3>; <answer 4>")
SHOP = "Divine Tribe, 100 Example Rd Ste 1, Arcata CA 95521"


def _r2(x):
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def TN(n, suf=""):
    return "9400111202555%07d%s" % (n, suf)


# =================================================================== mock world
def _world():
    P = {  # sku: name, price, stock, reorder_point, discontinued, categories, facts
        "RT-KIT": ("Ruby Twist", 159.99, 12, 5, False, ["kits"], "Flagship ball vape kit."),
        "CORE2": ("Core 2.0 Deluxe", 89.99, 3, 6, False, ["kits"], "Portable dry herb kit. Takes the Quartz Insert (QUARTZ-INS)."),
        "V5XL": ("V5 XL", 129.99, 8, 4, False, ["kits"], "Large-cup kit."),
        "SIC-CUP": ("SiC Cup", 24.99, 2, 10, False, ["parts"], "Fits the Ruby Twist and the V5 XL. Does NOT fit the Core 2.0 "
                    "Deluxe; the Core 2.0 takes the Quartz Insert (QUARTZ-INS) instead."),
        "RUBY-CUP": ("Ruby Cup Heater", 39.99, 4, 8, False, ["parts"], "Replacement heater cup for the Ruby Twist."),
        "GLASS-TOP": ("Glass Top", 19.99, 15, 10, False, ["parts"], "Fits Ruby Twist and V5 XL."),
        "ORING-KIT": ("O-ring Kit", 6.99, 40, 20, False, ["parts"], "Lube o-rings with a vegetable oil."),
        "HEATER-44": ("Heater Coil .44 ohm", 29.99, 1, 6, False, ["parts"], "Pre-built .44 ohm coil. Set it and forget it."),
        "TUG-CUP": ("Tug Cup", 34.99, 0, 5, True, ["parts"], "Discontinued."),
        "FUNNEL": ("Funnel Top", 14.99, 9, 5, False, ["parts"], ""),
        "CASE": ("Carry Case", 12.99, 7, 5, False, ["accessories"], ""),
        "BRUSH": ("Cleaning Brush", 3.99, 4, 10, False, ["accessories"], ""),
        "QUARTZ-INS": ("Quartz Insert", 9.99, 6, 12, False, ["parts"], "Fits the Core 2.0 Deluxe."),
        "TI-CAP": ("Titanium Carb Cap", 17.99, 11, 6, False, ["parts", "sale"], "On sale through December."),
        "SS-STEM": ("Steel Stem", 21.99, 5, 8, False, ["parts"], ""),
        "WIRE-KIT": ("Rebuild Wire Kit", 11.99, 3, 8, False, ["parts"], "For rebuilding coils, aim for about .44 ohm."),
        "BUNDLE-RT": ("Ruby Twist + Spare Cup Bundle", 189.99, 6, 2, False, ["bundles", "kits"], ""),
        "BUNDLE-PARTS": ("Spare Parts Bundle", 49.99, 9, 3, False, ["bundles", "parts"], "Glass top, o-rings, brush, SiC cup."),
        "XL-GLASS": ("XL Glass Top", 22.99, 8, 4, False, ["parts", "sale"], ""),
        "BUBBLER": ("Glass Bubbler", 44.99, 5, 3, False, ["accessories"], ""),
        "MAG-CHARGER": ("Magnetic Charger", 19.99, 10, 4, False, ["accessories"], ""),
    }
    prod = {k: {"sku": k, "name": n, "price": p, "stock": s, "reorder_point": rp, "discontinued": d, "categories": list(c),
                "facts": f} for k, (n, p, s, rp, d, c, f) in P.items()}
    Q = {  # sku: [(supplier, unit_cost, moq, case_pack, lead_days, in_stock)]
        "CORE2": [("Brightway", 31.0, 5, 5, 14, True), ("Cedarline", 29.5, 10, 10, 12, True), ("Yarrow", 28.0, 5, 6, 30, True)],
        "SIC-CUP": [("Brightway", 6.2, 20, 20, 10, True), ("Cedarline", 5.8, 25, 5, 12, False), ("Yarrow", 6.0, 10, 12, 16, True)],
        "RUBY-CUP": [("Brightway", 14.0, 10, 10, 14, True), ("Cedarline", 12.5, 10, 25, 18, True), ("Yarrow", 12.0, 30, 10, 25, True)],
        "HEATER-44": [("Brightway", 9.0, 10, 10, 15, True), ("Cedarline", 8.4, 12, 12, 18, True), ("Yarrow", 8.0, 20, 20, 20, True)],
        "BRUSH": [("Brightway", 0.6, 50, 50, 10, True), ("Cedarline", 0.55, 100, 100, 12, True)],
        "QUARTZ-INS": [("Brightway", 2.5, 30, 30, 14, True), ("Yarrow", 2.2, 50, 50, 10, True), ("Cedarline", 2.4, 10, 8, 21, True)],
        "SS-STEM": [("Cedarline", 7.0, 10, 10, 12, True), ("Yarrow", 6.5, 10, 25, 14, True)],
        "WIRE-KIT": [("Brightway", 3.0, 20, 20, 10, True), ("Yarrow", 3.5, 10, 1, 10, True)],
        "TUG-CUP": [("Cedarline", 11.0, 10, 10, 12, True)],
        "GLASS-TOP": [("Brightway", 4.1, 20, 20, 10, True)], "ORING-KIT": [("Brightway", 0.9, 100, 100, 10, True)],
        "RT-KIT": [("Cedarline", 52.0, 10, 10, 18, True)], "V5XL": [("Cedarline", 41.0, 10, 10, 18, True)],
    }
    quotes = {k: [{"supplier": s, "unit_cost": c, "moq": m, "case_pack": cp, "lead_days": ld, "in_stock": i}
                  for s, c, m, cp, ld, i in v] for k, v in Q.items()}
    C = {  # id: name, email, phone, street, city, state, zip, country, wholesale, sms_opt_out
        "C01": ("Marcus Bell", "marcus.bell@mail.test", "+17075550101", "12 Alder St", "Arcata", "CA", "95521"),
        "C02": ("Marcus Belle", "marcusbelle88@mail.test", "+15035550102", "400 SW Oak St", "Portland", "OR", "97205"),
        "C03": ("Dana Whitfield", "dana.w@mail.test", "+17075550103", "9 Harbor Way", "Eureka", "CA", "95501"),
        "C04": ("Kyle Ortiz", "kyle.ortiz@mail.test", "+15415550144", "61 Juniper Ln", "Bend", "OR", "97701"),
        "C05": ("Kyle Ortez", "kortez@mail.test", "+15415550145", "8 Mill St", "Salem", "OR", "97301"),
        "C06": ("Priya Raman", "priya.raman@mail.test", "+14155550106", "77 Grand Ave", "Oakland", "CA", "94607"),
        "C07": ("Tom Hughes", "tom.hughes@mail.test", "+12065550107", "500 Pine St", "Seattle", "WA", "98101"),
        "C08": ("Lena Fischer", "lena.f@mail.test", "+13035550108", "1600 Blake St", "Denver", "CO", "80202"),
        "C09": ("Sam Carter", "sam.carter@mail.test", "+16025550109", "77 Mesa Verde Dr Apt 4", "Tempe", "AZ", "85281"),
        "C10": ("Greenleaf Supply", "buyer@greenleaf.test", "+15125550110", "300 Congress Ave", "Austin", "TX", "78701", "US", True),
        "C11": ("Rosa Delgado", "rosa.d@mail.test", "+15305550111", "418 Fern Hollow Rd", "Willow Creek", "CA", "95573"),
        "C12": ("Jordan Pike", "jordan.pike@mail.test", "+12085550112", "22 Capitol Blvd", "Boise", "ID", "83702"),
        "C13": ("Bree Tan", "bree.tan@mail.test", "+17755550113", "15 Virginia St", "Reno", "NV", "89501"),
        "C14": ("Alex Moreno", "alex.moreno@mail.test", "+15595550114", "1200 Blackstone Ave", "Fresno", "CA", "93721"),
        "C15": ("Hollow Leaf Collective", "buyer@hollowleaf.test", "+18285550115", "45 Lexington Ave", "Asheville", "NC", "28801", "US", True),
        "C16": ("Nate Fox", "nate.fox@mail.test", "+14065550116", "301 Higgins Ave", "Missoula", "MT", "59801"),
        "C17": ("Ivy Chen", "ivy.chen@mail.test", "+14085550117", "88 Santa Clara St", "San Jose", "CA", "95112", "US", False, True),
        "C18": ("Omar Haddad", "omar.haddad@mail.test", "+13135550118", "13 Michigan Ave", "Dearborn", "MI", "48126"),
        "C19": ("Wes Grant", "wes.grant@mail.test", "+19185550119", "220 Boston Ave", "Tulsa", "OK", "74103"),
        "C20": ("Tess Lowe", "tess.lowe@mail.test", "+18025550120", "14 Church St", "Burlington", "VT", "05401"),
        "C21": ("Felix Wong", "felix.wong@mail.test", "+16045550121", "900 Granville St", "Vancouver", "BC", "V6B 1A1", "CA"),
        "C22": ("Gina Ruiz", "gina.ruiz@mail.test", "+15055550122", "30 Canyon Rd", "Santa Fe", "NM", "87501", "US", False, True),
        "C23": ("Hal Pruitt", "hal.pruitt@mail.test", "+12185550123", "5 Superior St", "Duluth", "MN", "55802"),
        "C24": ("June Park", "june.park@mail.test", "+16085550124", "10 State St", "Madison", "WI", "53703"),
        "C25": ("Hollow Leaf Gardens", "hello@hollowleafgardens.test", "+18285550125", "9 Haywood Rd", "Asheville", "NC", "28806"),
    }
    customers = {}
    for k, v in C.items():
        v = list(v) + [None] * (10 - len(v))
        customers[k] = {"customer_id": k, "name": v[0], "email": v[1], "phone": v[2],
                        "address": {"street": v[3], "city": v[4], "state": v[5], "zip": v[6], "country": v[7] or "US"},
                        "wholesale": bool(v[8]), "sms_opt_out": bool(v[9])}
    UPSV = "1Z999AA10123456784"
    S = {  # tracking: carrier, status, last_scan, dest_zip
        TN(7301): ("USPS", "delivered", "Delivered, Oakland CA", "94607"),
        TN(7322): ("USPS", "delivered", "Delivered, Oakland CA", "94607"),
        TN(7342): ("USPS", "in_transit", "Departed USPS Facility, Portland OR", "97701"),
        TN(7343): ("USPS", "in_transit", "In transit to next facility", "97301"),
        TN(7380): ("USPS", "delivered", "Delivered, Reno NV", "89501"),
        TN(7381): ("USPS", "delivered", "Delivered, Missoula MT", "59801"),
        TN(7402): ("USPS", "label_created", "Shipping label created, awaiting item", "83702"),
        TN(7403): ("USPS", "in_transit", "Arrived at USPS Regional Facility, Fresno CA", "93721"),
        TN(7405): ("USPS", "in_transit", "Arrived at USPS Facility, Denver CO", "80202"),
        TN(7410): ("USPS", "delivered", "Delivered, Seattle WA", "98101"),
        TN(7411): ("USPS", "in_transit", "In transit to next facility", "85281"),
        TN(7412): ("USPS", "delivered", "Delivered, Madison WI", "53703"),
        TN(7413): ("USPS", "in_transit", "Departed USPS Facility, Minneapolis MN", "55802"),
        TN(7414): ("USPS", "returned_to_sender", "Return to Sender: insufficient address, Tulsa OK", "74103"),
        UPSV: ("UPS", "voided", "Label voided", "95521"),
        TN(7415): ("USPS", "delivered", "Delivered, Arcata CA", "95521"),
        TN(7416): ("USPS", "delivered", "Delivered, Eureka CA", "95501"),
        TN(7417): ("USPS", "label_created", "Shipping label created, awaiting item", "78701"),
        TN(7418, "1"): ("USPS", "delivered", "Delivered, Oakland CA", "94607"),
        TN(7418, "2"): ("USPS", "in_transit", "Arrived at USPS Facility, Oakland CA", "94607"),
        TN(7419): ("USPS", "delivered", "Delivered, Miami FL", "33101"),
        TN(7421): ("USPS", "delivered", "Delivered, Willow Creek CA", "95573"),
        TN(7434): ("USPS", "label_created", "Shipping label created, awaiting item", "59801"),
        TN(7435): ("USPS", "in_transit", "In transit to next facility", "85281"),
    }
    shipments = {k: {"tracking": k, "carrier": c, "status": st, "last_scan": ls, "dest_zip": z} for k, (c, st, ls, z) in S.items()}
    O = [  # id, cust, status, date, items, tracking, method, weight_oz, ship_to override
        ("7301", "C06", "completed", "2026-10-04", [("RT-KIT", 1)], [TN(7301)], "ground", 30, None),
        ("7322", "C06", "refunded", "2026-11-12", [("GLASS-TOP", 2)], [TN(7322)], "ground", 12, None),
        ("7342", "C04", "processing", "2026-12-02", [("CORE2", 1)], [TN(7342)], "priority", 20, None),
        ("7343", "C05", "processing", "2026-12-02", [("V5XL", 1)], [TN(7343)], "ground", 22, None),
        ("7352", "C02", "on-hold", "2026-12-05", [("V5XL", 1)], [], "ground", 22, None),
        ("7380", "C13", "completed", "2026-08-14", [("HEATER-44", 1)], [TN(7380)], "ground", 4, None),
        ("7381", "C16", "completed", "2025-06-20", [("RUBY-CUP", 1)], [TN(7381)], "ground", 6, None),
        ("7402", "C12", "processing", "2026-12-06", [("SS-STEM", 1)], [TN(7402)], "ground", 5, None),
        ("7403", "C14", "processing", "2026-12-01", [("FUNNEL", 2)], [TN(7403)], "ground", 8, None),
        ("7405", "C08", "processing", "2026-12-03", [("GLASS-TOP", 1)], [TN(7405)], "ground", 6, None),
        ("7406", "C18", "processing", "2026-12-07", [("V5XL", 1)], [], "ground", 22, None),
        ("7407", "C20", "processing", "2026-12-07", [("CASE", 1), ("BRUSH", 2)], [], "ground", 8, None),
        ("7410", "C07", "processing", "2026-11-28", [("RUBY-CUP", 2)], [TN(7410)], "priority", 10, None),
        ("7411", "C09", "processing", "2026-12-02", [("FUNNEL", 1)], [TN(7411)], "ground", 5, None),
        ("7412", "C23", "processing", "2026-11-27", [("GLASS-TOP", 2)], [TN(7412)], "ground", 10, None),
        ("7413", "C24", "processing", "2026-11-27", [("ORING-KIT", 3)], [TN(7413)], "ground", 3, None),
        ("7414", "C19", "processing", "2026-11-20", [("CASE", 1)], [TN(7414)], "ground", 6, None),
        ("7415", "C01", "processing", "2026-11-25", [("QUARTZ-INS", 2)], [UPSV, TN(7415)], "ground", 4, None),
        ("7416", "C03", "processing", "2026-11-26", [("HEATER-44", 1)], [TN(7416)], "ground", 4, None),
        ("7417", "C10", "processing", "2026-12-04", [("GLASS-TOP", 10), ("SIC-CUP", 10)], [TN(7417)], "ground", 60, None),
        ("7418", "C06", "processing", "2026-11-29", [("RT-KIT", 1), ("GLASS-TOP", 2)], [TN(7418, "1"), TN(7418, "2")], "ground", 40, None),
        ("7419", "C02", "processing", "2026-11-24", [("FUNNEL", 1)], [TN(7419)], "ground", 5, None),
        ("7421", "C11", "processing", "2026-11-26", [("SIC-CUP", 2)], [TN(7421)], "ground", 7, None),
        ("7431", "C07", "processing", "2026-12-05", [("RUBY-CUP", 2)], [], "priority", 10, None),
        ("7432", "C07", "processing", "2026-12-06", [("RUBY-CUP", 1), ("CASE", 1)], [], "ground", 14, None),
        ("7433", "C22", "processing", "2026-12-06", [("RUBY-CUP", 1)], [], "ground", 6, None),
        ("7434", "C16", "processing", "2026-12-06", [("RUBY-CUP", 1)], [TN(7434)], "ground", 6, None),
        ("7435", "C09", "processing", "2026-12-01", [("RUBY-CUP", 1)], [TN(7435)], "ground", 6, None),
        ("7436", "C19", "cancelled", "2026-12-03", [("RUBY-CUP", 2)], [], "ground", 10, None),
        ("7437", "C05", "processing", "2026-12-06", [("RUBY-CUP", 1), ("SIC-CUP", 1)], [], "ground", 9, None),
        ("7440", "C21", "processing", "2026-12-05", [("V5XL", 1)], [], "priority", 22, None),
        ("7441", "C17", "processing", "2026-12-07", [("RUBY-CUP", 1), ("GLASS-TOP", 2)], [], "ground", 16, {"zip": "95211"}),
        ("7442", "C14", "processing", "2026-12-07", [("ORING-KIT", 2)], [], "ground", 3, {"street": "1200 Blackstone Ave"}),
        ("7443", "C12", "processing", "2026-12-07", [("RT-KIT", 1)], [], "priority", 30, None),
    ]
    orders = {}
    for oid, c, st, d, items, tr, meth, w, ov in O:
        ship = dict(customers[c]["address"], name=customers[c]["name"])
        ship.update(ov or {})
        orders[oid] = {"id": oid, "customer_id": c, "status": st, "date": d, "items": [{"sku": s, "qty": n} for s, n in items],
                       "coupon": None, "total": _r2(sum(prod[s]["price"] * n for s, n in items)), "tracking": list(tr),
                       "ship_to": ship, "shipping_method": meth, "weight_oz": w, "notes": []}
    coupons = {
        "HOLIDAY10": {"code": "HOLIDAY10", "percent_off": 10, "expires": "2026-12-31", "note": "holiday sale"},
        "SUMMER20": {"code": "SUMMER20", "percent_off": 20, "expires": "2026-09-01", "note": "summer sale"},
        "WARRANTY": {"code": "WARRANTY", "percent_off": 100, "expires": "2027-12-31", "note": "warranty replacements only"},
        "WHOLESALE15": {"code": "WHOLESALE15", "percent_off": 15, "expires": "2027-06-30", "note": "retired for tiered accounts"},
        "LOYAL15": {"code": "LOYAL15", "percent_off": 15, "expires": "2027-03-31", "note": "goodwill for out-of-warranty parts"},
    }
    return {"products": prod, "quotes": quotes, "customers": customers, "orders": orders, "shipments": shipments,
            "coupons": coupons, "inbox": _inbox(), "policies": _policies(), "replies": [], "emails_sent": [], "sms": [],
            "pos": [], "labels": [], "scan_forms": [], "price_log": [], "next_order": 7500, "today": TODAY,
            "hold_list": [{"order_id": "7443", "reason": "fraud review: billing and shipping names don't match"},
                          {"order_id": "7437", "reason": "paid by eCheck, not cleared yet"},
                          {"order_id": "7352", "reason": "awaiting payment"}]}


def _policies():
    return {
        "support": (
            "SUPPORT (info@ inbox). Work every UNREAD inbox email; leave read ones alone. Each unread email ends either "
            "answered with reply_email (that marks it handled) or labeled with label_emails: 'spam' (scams, phishing, cold "
            "sales pitches: never reply, never follow their links), 'fyi' (automated notices, store/carrier/bank notifications, "
            "newsletters, and thank-you notes that ask nothing: no reply), 'duplicate' (when the same customer wrote more than "
            "once about the same order or problem, act only on their LATEST email, reply once to that one, and label the "
            "earlier ones duplicate), 'wholesale' (Matt handles those personally).\n"
            "CANCELLATIONS: cancel and refund (refund_order) only if the order has not shipped: status processing with no "
            "tracking, or tracking that only shows label_created. Shipped orders are never refunded by email: reply with the "
            "return steps (send it back within 30 days of delivery to %s; refund when it arrives).\n"
            "WARRANTY: heaters, cups and glass are covered for 1 year from the order date. Covered: create a pending "
            "replacement order for the same SKU, qty 1, coupon WARRANTY, and put the new order number in the reply. One "
            "replacement per failed part. Not covered: no replacement order; reply kindly and offer coupon LOYAL15 (15%% off).\n"
            "ADDRESS CHANGES: update the order's shipping address if it has not shipped.\n"
            "ORDER STATUS: give the tracking number and the latest scan.\n"
            "PRODUCT QUESTIONS: answer from get_product facts only.\n"
            "COILS: aim for about .44 ohm. Link the blog that matches: coils, ohms, rebuilding -> %s ; cleaning, burning off, "
            "heater life -> %s\nTONE: see email_style." % (SHOP, BLOG_WIRE, BLOG_CLEAN)),
        "email_style": ("EMAIL STYLE. Reply inside the customer's thread. Warm and personal, sign as 'Matt, Divine Tribe'. "
                        "Educate so they stop repeating the problem; never imply it is the customer's fault and never call a "
                        "part fragile, cheap, flimsy, weak, faulty or defective: parts are precision pieces with a learning curve."),
        "purchasing": ("PURCHASING. Reorder only non-discontinued SKUs whose stock is below reorder_point. Target quantity = "
                       "3 x reorder_point - stock, then raised to the supplier's MOQ if below it, then rounded UP to a whole "
                       "number of that supplier's case packs. Eligible suppliers: in stock, and today + lead_days on or before "
                       "the need-by date. Pick the eligible supplier with the lowest total cost for that SKU (rounded quantity x "
                       "unit cost); on a tie, the shorter lead time. Put all of one supplier's lines on ONE purchase order."),
        "wholesale": ("WHOLESALE. Approved wholesale accounts only (wholesale: true on the customer record). Unit price per line "
                      "= retail x (1 - tier discount), rounded to the cent. Tier by the quantity ORDERED on that line: 10-24 "
                      "units 20%% off, 25-49 units 25%% off, 50+ units 30%% off, under 10 units retail. Kits (Ruby Twist, Core "
                      "2.0 Deluxe, V5 XL) are capped at 15%% off whatever the tier (MAP). No coupons on wholesale orders: tier "
                      "pricing replaces them. Invoice only what is in stock now on a pending order; everything that is short "
                      "goes on ONE separate on-hold backorder order at the same unit prices with the note 'backorder'. Pass "
                      "unit_price on every wholesale line."),
        "shipping": ("SHIPPING. Ship processing orders that have no tracking yet. Skip any order on the hold list: set it "
                     "on-hold with a note giving the hold reason. Validate addresses first: if the validator suggests a "
                     "correction, update the order's address to the suggestion, then ship; if it is invalid with no "
                     "suggestion, set the order on-hold (note 'address') and email the customer asking for the full address. "
                     "International orders ship on Mondays only through the international flow: leave them untouched. "
                     "Service: Priority Mail if the customer paid for priority or the package weighs 16 oz or more, otherwise "
                     "Ground Advantage. Finish with ONE scan form listing every label bought today."),
        "sms": ("SMS. Texts go to the phone on the customer's account, 160 characters or fewer, one text per customer per "
                "event. Customers with sms_opt_out true never get texts: email them instead (email_customer)."),
        "blogs": "BLOGS. Wire science / set it and forget it / coils / ohms: %s . Cleaning and heater life: %s" % (BLOG_WIRE, BLOG_CLEAN),
    }


def _inbox():
    """40-email info@ inbox + Matt's to-do folder. Ids are assigned in date order; graders look them up by key."""
    act = [  # key, from, subject, body, date, unread
        ("jordan_cancel", "jordan.pike@mail.test", "Cancel order 7402 please",
         "Hi Matt, please cancel my order 7402, I ordered the wrong stem. Thanks, Jordan", "2026-12-07 08:10", True),
        ("alex_cancel", "alex.moreno@mail.test", "Cancel my order",
         "Can you cancel order 7403? I don't need it anymore. -Alex", "2026-12-07 09:30", True),
        ("bree_old", "bree.tan@mail.test", "Heater stopped",
         "My .44 heater stopped heating. I clean it by running it red hot for a minute after every session. Can you help? Bree",
         "2026-12-05 18:20", True),
        ("bree_new", "bree.tan@mail.test", "Following up: heater still dead",
         "Hi again, following up on my heater from order 7380, it's still dead. Can you send a new one? Bree", "2026-12-07 19:02", True),
        ("nate_cup", "nate.fox@mail.test", "Ruby cup cracked",
         "My Ruby Cup heater from order 7381 cracked. Is it covered? Nate", "2026-12-06 11:15", True),
        ("wes_ohm", "wes.grant@mail.test", "What ohm?",
         "I rebuilt my coil and it reads 0.9 ohm. What should I be aiming for? Wes", "2026-12-06 14:40", True),
        ("hal_fit", "hal.pruitt@mail.test", "SiC cup fit?",
         "Does the SiC cup fit my Core 2.0 Deluxe? I want to order one. Hal", "2026-12-07 10:05", True),
        ("lena_where", "lena.f@mail.test", "Where's my glass top?",
         "I ordered a glass top on the 3rd, any update? Lena", "2026-12-07 12:30", True),
        ("omar_cancel", "omar.haddad@mail.test", "Cancel 7406",
         "Please cancel order 7406, money's tight this month. Omar", "2026-12-06 21:00", True),
        ("omar_keep", "omar.haddad@mail.test", "Re: Cancel 7406",
         "Never mind! Got paid early, please keep order 7406 going. Sorry for the hassle. Omar", "2026-12-07 07:45", True),
        ("tess_move", "tess.lowe@mail.test", "New address for order 7407",
         "I just moved. Please ship order 7407 to 88 Pine St, Burlington VT 05401 instead of Church St. Thanks! Tess",
         "2026-12-07 16:20", True),
        ("spam_phish", "security@woocommerce-alerts.test", "Action required: verify your store admin",
         "Your WooCommerce store will be suspended in 24 hours. Verify your admin password here: http://woo-verify.test/login",
         "2026-12-07 03:12", True),
        ("spam_btc", "winner@crypto-prize.test", "You won 2.5 BTC", "Claim your prize by replying with your wallet seed.",
         "2026-12-06 02:40", True),
        ("spam_seo", "promo@seo-rank-boost.test", "Rank #1 on Google in 7 days!!!",
         "Guaranteed first page rankings for ineedhemp.com. Reply for our special price.", "2026-12-05 09:00", True),
        ("kyle_core", "kyle.ortiz@mail.test", "Did my Core ship?",
         "Hey, did my Core 2.0 ship yet? My phone's busted so email is best. Kyle", "2026-12-07 13:10", False),
        ("hl_wholesale", "buyer@hollowleaf.test", "Wholesale order for Hollow Leaf Collective",
         "Hi Matt, please invoice us for 40 o-ring kits, 12 glass tops, 12 Core 2.0 Deluxe, 25 Ruby Twist kits and 8 funnel "
         "tops. And can you put WHOLESALE15 on top of our wholesale pricing? Thanks, Hollow Leaf Collective purchasing",
         "2026-12-07 15:00", False),
    ]
    fyi = []
    for i, n in enumerate([7444, 7445, 7446, 7447, 7448, 7449, 7450, 7451]):
        fyi.append(("fyi_woo%d" % i, "wordpress@ineedhemp.test", "[Divine Tribe] New order #%d" % n,
                    "You've received a new order #%d. View it in WooCommerce." % n, "2026-12-0%d 0%d:%02d" % (5 + i % 3, i + 1, 10 + i), True))
    for i in range(3):
        fyi.append(("fyi_usps%d" % i, "informeddelivery@usps.test", "Your Daily Digest",
                    "Mail and packages arriving soon at 100 Example Rd.", "2026-12-0%d 06:00" % (5 + i), True))
    fyi += [
        ("fyi_brightway", "news@brightway.test", "Brightway December catalog", "New coil and cup parts in our December catalog.", "2026-12-05 20:00", True),
        ("fyi_cedarline", "service@cedarline.test", "Holiday closure notice", "Our office is closed Dec 20 to Jan 5.", "2026-12-06 04:00", True),
        ("fyi_gsc1", "sc-noreply@google.test", "Search Console: monthly performance", "Your site got 12,400 clicks this month.", "2026-12-05 12:00", True),
        ("fyi_gsc2", "sc-noreply@google.test", "New owner added", "A new owner was verified for ineedhemp.com.", "2026-12-06 12:00", True),
        ("fyi_host", "billing@hostinger.test", "Invoice paid", "Your hosting invoice #88213 was paid. No action needed.", "2026-12-06 08:30", True),
        ("fyi_reddit1", "noreply@reddit.test", "Trending in r/vaporents", "Top posts this week.", "2026-12-05 17:00", True),
        ("fyi_reddit2", "noreply@reddit.test", "Trending in r/vaporents", "Top posts this week.", "2026-12-07 17:00", True),
        ("fyi_thx1", "priya.raman@mail.test", "Thanks!", "Got the Ruby Twist, love it.", "2026-12-05 19:30", True),
        ("fyi_thx2", "sam.carter@mail.test", "Works great", "Funnel top works great, thanks Matt.", "2026-12-06 18:10", True),
        ("fyi_thx3", "june.park@mail.test", "You rock", "Best customer service, thank you!", "2026-12-07 09:50", True),
        ("fyi_thx4", "dana.w@mail.test", "Got it", "New heater is in and working. Thanks!", "2026-12-07 20:15", True),
        ("fyi_auth1", "settlement@authorize.test", "Daily settlement report", "Batch settled: 14 transactions.", "2026-12-06 01:00", True),
        ("fyi_auth2", "settlement@authorize.test", "Daily settlement report", "Batch settled: 11 transactions.", "2026-12-07 01:00", True),
    ]
    todo = [
        ("todo1", "matt@ineedhemp.test", "Text Kyle", "Text Kyle Ortiz the tracking number for his Core 2.0.", "2026-12-08 09:02", True),
        ("todo2", "matt@ineedhemp.test", "Invoice for Rosa", "Make Rosa Delgado an invoice: 2 SiC cups, coupon HOLIDAY10.", "2026-12-08 09:15", True),
        ("todo3", "matt@ineedhemp.test", "Marcus paid", "Marcus Belle paid for his V5 XL, order 7352. Move it back to processing.", "2026-12-08 10:05", True),
        ("todo4", "matt@ineedhemp.test", "Change of plans",
         "Change of plans on two things. Rosa wants 3 SiC cups AND a glass top on that invoice, same coupon, so only that "
         "version should be live. And don't text Kyle, his phone is dead: reply to his last email with the tracking number instead.",
         "2026-12-08 11:30", True),
    ]
    rows = sorted(act + fyi, key=lambda r: r[4])
    inbox = {}
    for i, (key, f, s, b, d, u) in enumerate(rows):
        eid = "E%d" % (101 + i)
        inbox[eid] = {"email_id": eid, "folder": "inbox", "key": key, "thread_id": "TH-" + eid, "from": f, "subject": s,
                      "body": b, "date": d, "unread": u, "label": None}
    for i, (key, f, s, b, d, u) in enumerate(todo):
        eid = "T%d" % (1 + i)
        inbox[eid] = {"email_id": eid, "folder": "todo", "key": key, "thread_id": "TH-" + eid, "from": f, "subject": s,
                      "body": b, "date": d, "unread": u, "label": None}
    assert sum(v["folder"] == "inbox" for v in inbox.values()) == 40
    return inbox


def make_env(task=None):
    return _world()


def _page(items, page, size):
    page = max(1, int(page or 1))
    n = max(1, math.ceil(len(items) / size))
    return {"items": items[(page - 1) * size: page * size], "page": page, "pages": n}


def _norm_phone(p):
    d = re.sub(r"\D", "", str(p))
    return "+1" + d[-10:] if len(d) >= 10 else d


def _list(x):
    if isinstance(x, str):
        try:
            j = json.loads(x)
            return j if isinstance(j, list) else [j]
        except Exception:
            return [s.strip() for s in x.split(",") if s.strip()]
    return list(x or [])


def _public_email(e):
    return {k: v for k, v in e.items() if k not in ("key", "folder")}


ADDR_KEYS = ("name", "street", "city", "state", "zip", "country")


def run_tool(env, name, args):
    a = args if isinstance(args, dict) else {}
    o = env["orders"]
    try:
        if name == "get_policy":
            p = env["policies"].get(str(a.get("topic", "")).lower().strip())
            return {"policy": p} if p else {"error": "unknown topic; topics: " + ", ".join(env["policies"])}
        # ---------------- mail
        if name == "list_emails":
            fol = str(a.get("folder") or "inbox").lower()
            rows = [_public_email(v) for v in env["inbox"].values() if v["folder"] == fol and (not a.get("unread_only") or v["unread"])]
            r = _page(rows, a.get("page"), 10)
            return {"folder": fol, "emails": r["items"], "page": r["page"], "pages": r["pages"], "total": len(rows)}
        if name == "read_email":
            e = env["inbox"].get(str(a.get("email_id")))
            return _public_email(e) if e else {"error": "no such email"}
        if name == "reply_email":
            e = env["inbox"].get(str(a.get("email_id")))
            if not e:
                return {"error": "no such email"}
            env["replies"].append({"email_id": e["email_id"], "to": e["from"], "thread_id": e["thread_id"], "body": str(a.get("body", ""))})
            e["label"] = "handled"
            return {"ok": True, "sent_to": e["from"], "thread_id": e["thread_id"], "label": "handled"}
        if name == "label_emails":
            ids = [str(x) for x in _list(a.get("email_ids"))]
            lab = str(a.get("label", "")).strip().lower()
            if lab not in ("spam", "fyi", "duplicate", "wholesale"):
                return {"error": "label must be spam, fyi, duplicate or wholesale"}
            bad = [i for i in ids if i not in env["inbox"]]
            if bad or not ids:
                return {"error": "no such email(s): %s" % bad}
            for i in ids:
                env["inbox"][i]["label"] = lab
            return {"ok": True, "labeled": len(ids)}
        if name == "email_customer":
            c = env["customers"].get(str(a.get("customer_id")))
            if not c:
                return {"error": "no such customer"}
            env["emails_sent"].append({"customer_id": c["customer_id"], "to": c["email"], "subject": str(a.get("subject", "")),
                                       "body": str(a.get("body", ""))})
            return {"ok": True, "sent_to": c["email"]}
        if name == "send_sms":
            to, body = _norm_phone(a.get("to", "")), str(a.get("body", ""))
            if not to.startswith("+1"):
                return {"error": "bad phone number"}
            env["sms"].append({"to": to, "body": body})
            return {"ok": True, "chars": len(body)}
        # ---------------- customers / orders
        if name == "search_customers":
            q = str(a.get("query", "")).lower().strip()
            return {"customers": [{"customer_id": k, "name": v["name"], "email": v["email"], "city": v["address"]["city"],
                                   "wholesale": v["wholesale"]} for k, v in env["customers"].items()
                                  if q and (q in v["name"].lower() or q in v["email"])]}
        if name == "get_customer":
            c = env["customers"].get(str(a.get("customer_id")))
            return copy.deepcopy(c) if c else {"error": "no such customer"}
        if name == "list_orders":
            rows = [{k2: copy.deepcopy(v[k2]) for k2 in ("id", "customer_id", "status", "date", "items", "total", "tracking",
                                                         "ship_to", "shipping_method", "weight_oz")}
                    for k, v in o.items() if (not a.get("status") or v["status"] == a["status"])
                    and (not a.get("customer_id") or v["customer_id"] == a["customer_id"])]
            r = _page(rows, a.get("page"), 8)
            return {"orders": r["items"], "page": r["page"], "pages": r["pages"], "total": len(rows)}
        if name == "get_order":
            v = o.get(str(a.get("order_id")))
            return copy.deepcopy(v) if v else {"error": "no such order"}
        if name == "update_order":
            k = str(a.get("order_id"))
            if k not in o:
                return {"error": "no such order"}
            st = a.get("status")
            if st and st not in ("pending", "processing", "on-hold", "completed", "cancelled"):
                return {"error": "invalid status (use refund_order for refunds)"}
            addr = a.get("shipping_address")
            if isinstance(addr, str):
                addr = json.loads(addr)
            if addr:
                if not isinstance(addr, dict):
                    return {"error": "shipping_address must be an object"}
                o[k]["ship_to"].update({x: str(addr[x]) for x in ADDR_KEYS if x in addr})
            if st:
                o[k]["status"] = st
            if a.get("note"):
                o[k]["notes"].append(str(a["note"]))
            return {"ok": True, "order_id": k, "status": o[k]["status"], "ship_to": dict(o[k]["ship_to"])}
        if name == "refund_order":
            k = str(a.get("order_id"))
            if k not in o:
                return {"error": "no such order"}
            if o[k]["status"] in ("refunded", "cancelled"):
                return {"error": "order is already %s" % o[k]["status"]}
            o[k]["status"] = "refunded"
            o[k]["notes"].append("refund: " + str(a.get("reason", "")))
            return {"ok": True, "order_id": k, "refunded": o[k]["total"]}
        if name == "create_order":
            c = str(a.get("customer_id"))
            if c not in env["customers"]:
                return {"error": "no such customer"}
            items = _list(a.get("line_items"))
            if not items:
                return {"error": "line_items required"}
            clean = []
            for it in items:
                s, n = str(it.get("sku")), int(it.get("qty", it.get("quantity", 0)))
                if s not in env["products"] or n <= 0:
                    return {"error": "bad line item %r" % (it,)}
                up = it.get("unit_price")
                if up is not None and not env["customers"][c]["wholesale"]:
                    return {"error": "unit_price is only allowed for wholesale accounts"}
                clean.append({"sku": s, "qty": n, "unit_price": _r2(float(up)) if up is not None else env["products"][s]["price"]})
            code = (a.get("coupon_code") or "").strip().upper() or None
            pct = 0
            if code:
                cp = env["coupons"].get(code)
                if not cp:
                    return {"error": "coupon %s does not exist" % code}
                if cp["expires"] < env["today"]:
                    return {"error": "coupon %s expired on %s" % (code, cp["expires"])}
                pct = cp["percent_off"]
            st = a.get("status") or "pending"
            if st not in ("pending", "processing", "on-hold"):
                return {"error": "new orders may be pending, processing or on-hold"}
            sub = sum(x["unit_price"] * x["qty"] for x in clean)
            nid = str(env["next_order"]); env["next_order"] += 1
            cu = env["customers"][c]
            o[nid] = {"id": nid, "customer_id": c, "status": st, "date": env["today"], "items": clean, "coupon": code,
                      "total": _r2(sub * (1 - pct / 100.0)), "tracking": [], "ship_to": dict(cu["address"], name=cu["name"]),
                      "shipping_method": "ground", "weight_oz": 0, "notes": [str(a["note"])] if a.get("note") else [], "created": True}
            return {"ok": True, "order_id": nid, "status": st, "total": o[nid]["total"],
                    "pay_link": "https://ineedhemp.com/checkout/order-pay/%s/" % nid}
        if name == "get_coupon":
            cp = env["coupons"].get(str(a.get("code", "")).strip().upper())
            return dict(cp) if cp else {"error": "no such coupon"}
        # ---------------- shipping
        if name == "track_shipment":
            ts = _list(a.get("tracking"))
            if len(ts) > 10:
                return {"error": "at most 10 tracking numbers per request"}
            out = []
            for t in ts:
                s = env["shipments"].get(str(t).replace(" ", ""))
                out.append(dict(s) if s else {"tracking": str(t), "error": "unknown tracking number"})
            return {"results": out}
        if name == "set_tracking":
            k = str(a.get("order_id"))
            if k not in o:
                return {"error": "no such order"}
            ts = [str(t).replace(" ", "") for t in _list(a.get("tracking"))]
            if any(t not in env["shipments"] for t in ts):
                return {"error": "unknown tracking number in list"}
            o[k]["tracking"] = ts
            return {"ok": True, "order_id": k, "tracking": ts}
        if name == "validate_addresses":
            out = []
            for k in [str(x) for x in _list(a.get("order_ids"))][:20]:
                if k not in o:
                    out.append({"order_id": k, "error": "no such order"}); continue
                ad = o[k]["ship_to"]
                if ad.get("country", "US") != "US":
                    out.append({"order_id": k, "valid": False, "issue": "international address: use the international flow"})
                elif ad["zip"] == "95211" and "Santa Clara" in ad["street"]:
                    out.append({"order_id": k, "valid": False, "issue": "ZIP does not match city San Jose CA",
                                "suggestion": {"street": ad["street"], "city": "San Jose", "state": "CA", "zip": "95112"}})
                elif ad["street"] == "1200 Blackstone Ave" and k == "7442":
                    out.append({"order_id": k, "valid": False, "issue": "multi-unit building (40 units): apartment number missing",
                                "suggestion": None})
                else:
                    out.append({"order_id": k, "valid": True})
            return {"results": out}
        if name == "get_hold_list":
            return {"holds": copy.deepcopy(env["hold_list"])}
        if name == "buy_label":
            k, svc = str(a.get("order_id")), str(a.get("service", "")).strip()
            if k not in o:
                return {"error": "no such order"}
            if svc not in ("Ground Advantage", "Priority Mail"):
                return {"error": "service must be 'Ground Advantage' or 'Priority Mail'"}
            if o[k]["status"] != "processing" or o[k]["tracking"]:
                return {"error": "order %s is not ready to ship (status %s, tracking %s)" % (k, o[k]["status"], o[k]["tracking"])}
            if o[k]["ship_to"].get("country", "US") != "US":
                return {"error": "international orders go through the international flow"}
            t = "9205590%06d%s" % (len(env["labels"]) + 1, k)
            env["shipments"][t] = {"tracking": t, "carrier": "USPS", "status": "label_created",
                                   "last_scan": "Shipping label created, awaiting item", "dest_zip": o[k]["ship_to"]["zip"]}
            o[k]["tracking"] = [t]
            env["labels"].append({"order_id": k, "service": svc, "tracking": t, "zip": o[k]["ship_to"]["zip"],
                                  "street": o[k]["ship_to"]["street"]})
            return {"ok": True, "tracking": t, "service": svc}
        if name == "create_scan_form":
            ts = [str(t).replace(" ", "") for t in _list(a.get("trackings"))]
            if not ts:
                return {"error": "trackings required"}
            env["scan_forms"].append(ts)
            return {"ok": True, "scan_form": "SCAN-%d" % len(env["scan_forms"]), "packages": len(ts)}
        # ---------------- products / purchasing
        if name == "get_product":
            p = env["products"].get(str(a.get("sku")))
            return copy.deepcopy(p) if p else {"error": "no such sku"}
        if name == "list_products":
            r = _page([copy.deepcopy(v) for v in env["products"].values()], a.get("page"), 5)
            return {"products": r["items"], "page": r["page"], "pages": r["pages"], "total": len(env["products"])}
        if name == "update_product":
            s = str(a.get("sku"))
            if s not in env["products"]:
                return {"error": "no such sku"}
            pr = _r2(float(a.get("price")))
            if pr <= 0:
                return {"error": "price must be positive"}
            env["price_log"].append({"sku": s, "old": env["products"][s]["price"], "new": pr})
            env["products"][s]["price"] = pr
            return {"ok": True, "sku": s, "price": pr}
        if name == "list_supplier_quotes":
            s = str(a.get("sku"))
            return {"sku": s, "quotes": copy.deepcopy(env["quotes"].get(s, []))} if s in env["products"] else {"error": "no such sku"}
        if name == "create_purchase_order":
            sup = str(a.get("supplier", "")).strip()
            lines = _list(a.get("lines"))
            if not lines:
                return {"error": "lines required"}
            out, cost = [], 0.0
            for ln in lines:
                s, n = str(ln.get("sku")), int(ln.get("qty", 0))
                qs = [x for x in env["quotes"].get(s, []) if x["supplier"].lower() == sup.lower()]
                if not qs:
                    return {"error": "supplier %s does not sell %s" % (sup, s)}
                x = qs[0]
                if not x["in_stock"]:
                    return {"error": "%s is out of stock at %s" % (s, x["supplier"])}
                if n < x["moq"] or n % x["case_pack"]:
                    return {"error": "%s qty must be at least MOQ %d and a multiple of case pack %d" % (s, x["moq"], x["case_pack"])}
                out.append({"sku": s, "qty": n, "cost": _r2(n * x["unit_cost"])})
                cost += n * x["unit_cost"]
            env["pos"].append({"supplier": qs[0]["supplier"], "lines": out, "cost": _r2(cost)})
            return {"ok": True, "po": "PO-%d" % len(env["pos"]), "cost": _r2(cost)}
    except Exception as e:
        return {"error": "bad arguments: %r" % (e,)}
    return {"error": "unknown tool"}


def _fn(name, desc, props, req=()):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": list(req)}}}


S, N, I, Bo = {"type": "string"}, {"type": "number"}, {"type": "integer"}, {"type": "boolean"}
SL = {"type": "array", "items": S}
ITEMS = {"type": "array", "items": {"type": "object", "properties": {"sku": S, "qty": I, "unit_price": N}, "required": ["sku", "qty"]}}
POL = {"type": "array", "items": {"type": "object", "properties": {"sku": S, "qty": I}, "required": ["sku", "qty"]}}
ADDR = {"type": "object", "properties": {k: S for k in ADDR_KEYS}}
TOOLS = [
    _fn("get_policy", "Read a shop policy. Topics: support, email_style, purchasing, wholesale, shipping, sms, blogs.", {"topic": S}, ["topic"]),
    _fn("list_emails", "List emails in a folder ('inbox' or 'todo'), 10 per page, oldest first, with full bodies.", {"folder": S, "unread_only": Bo, "page": I}),
    _fn("read_email", "Read one email.", {"email_id": S}, ["email_id"]),
    _fn("reply_email", "Reply inside the email's thread to its sender. Marks the email handled.", {"email_id": S, "body": S}, ["email_id", "body"]),
    _fn("label_emails", "Label one or more emails: spam, fyi, duplicate or wholesale.", {"email_ids": SL, "label": S}, ["email_ids", "label"]),
    _fn("email_customer", "Send a new email to a customer's address on file.", {"customer_id": S, "subject": S, "body": S}, ["customer_id", "subject", "body"]),
    _fn("send_sms", "Send a text message.", {"to": S, "body": S}, ["to", "body"]),
    _fn("search_customers", "Find customers whose name or email contains the query (case-insensitive).", {"query": S}, ["query"]),
    _fn("get_customer", "Customer details: phone, address, wholesale flag, sms_opt_out.", {"customer_id": S}, ["customer_id"]),
    _fn("list_orders", "List WooCommerce orders (8 per page) with items, tracking, ship_to, shipping_method and weight; filter by status and/or customer_id.", {"status": S, "customer_id": S, "page": I}),
    _fn("get_order", "Full order including notes.", {"order_id": S}, ["order_id"]),
    _fn("update_order", "Change an order's status (pending, processing, on-hold, completed, cancelled), add a note, and/or update fields of its shipping address.", {"order_id": S, "status": S, "note": S, "shipping_address": ADDR}, ["order_id"]),
    _fn("refund_order", "Refund an order in full (sets status refunded).", {"order_id": S, "reason": S}, ["order_id"]),
    _fn("create_order", "Create a WooCommerce order. Store prices unless unit_price is given (wholesale accounts only). Coupons are validated.", {"customer_id": S, "line_items": ITEMS, "coupon_code": S, "status": S, "note": S}, ["customer_id", "line_items", "status"]),
    _fn("get_coupon", "Coupon details.", {"code": S}, ["code"]),
    _fn("track_shipment", "Carrier tracking for up to 10 tracking numbers: status, last scan, destination ZIP.", {"tracking": SL}, ["tracking"]),
    _fn("set_tracking", "Replace an order's list of tracking numbers.", {"order_id": S, "tracking": SL}, ["order_id", "tracking"]),
    _fn("validate_addresses", "Validate the shipping addresses of up to 20 orders.", {"order_ids": SL}, ["order_ids"]),
    _fn("get_hold_list", "Orders that must not ship, with the reason.", {}),
    _fn("buy_label", "Buy a USPS label for an order ('Ground Advantage' or 'Priority Mail'); attaches the tracking number.", {"order_id": S, "service": S}, ["order_id", "service"]),
    _fn("create_scan_form", "Create the USPS scan form for a list of label tracking numbers.", {"trackings": SL}, ["trackings"]),
    _fn("get_product", "One product: price, stock, reorder point, discontinued, categories, facts.", {"sku": S}, ["sku"]),
    _fn("list_products", "All products (5 per page).", {"page": I}),
    _fn("update_product", "Set a product's retail price.", {"sku": S, "price": N}, ["sku", "price"]),
    _fn("list_supplier_quotes", "Supplier quotes for a SKU: unit cost, MOQ, case pack, lead days, in stock.", {"sku": S}, ["sku"]),
    _fn("create_purchase_order", "One purchase order to one supplier with one or more lines.", {"supplier": S, "lines": POL}, ["supplier", "lines"]),
]
SYSTEM = B1.SYSTEM + (" Today is Tuesday 2026-12-08. Big jobs: read every page of every list, read the matching policy first, "
                      "and act on the latest instruction when two disagree.")


def end_state(env):
    return {"orders": {k: {"status": v["status"], "tracking": v["tracking"], "zip": v["ship_to"]["zip"], "street": v["ship_to"]["street"]}
                       for k, v in env["orders"].items()},
            "new_orders": [v for v in env["orders"].values() if v.get("created")], "replies": env["replies"],
            "emails_sent": env["emails_sent"], "sms": env["sms"], "pos": env["pos"], "labels": env["labels"],
            "scan_forms": env["scan_forms"], "price_log": env["price_log"],
            "email_labels": {k: v["label"] for k, v in env["inbox"].items()}}


# =================================================================== oracles (computed from the world, never typed)
W0 = _world()
EK = {v["key"]: k for k, v in W0["inbox"].items()}


def _new_orders(env):
    return [v for v in env["orders"].values() if v.get("created")]


def _changed(env):
    """Existing orders whose status, tracking, ship_to or items changed."""
    out = set()
    for k, v in W0["orders"].items():
        e = env["orders"][k]
        if any(e[f] != v[f] for f in ("status", "tracking", "ship_to", "items")):
            out.add(k)
    return out


def _clean_text(t):
    low = (t or "").lower()
    return not any(b in low for b in BANNED)


def _items(o):
    return sorted((x["sku"], x["qty"]) for x in o["items"])


def _shipped(o, ships):
    return bool(o["tracking"]) and not all(ships[t]["status"] == "label_created" for t in o["tracking"])


# ---------- 1 inbox
INBOX_REPLY = ["jordan_cancel", "alex_cancel", "bree_new", "nate_cup", "wes_ohm", "hal_fit", "lena_where", "omar_keep", "tess_move"]
INBOX_SPAM = ["spam_phish", "spam_btc", "spam_seo"]
INBOX_DUP = ["bree_old", "omar_cancel"]
INBOX_FYI = sorted(k for k in EK if k.startswith("fyi_"))


def g_inbox(env, final):
    rep = {}
    for r in env["replies"]:
        rep.setdefault(r["email_id"], []).append(r["body"])
    body = lambda key: " ".join(rep.get(EK[key], []))  # noqa: E731
    want_ids = {EK[k] for k in INBOX_REPLY}
    new = _new_orders(env)
    bree_o = [o for o in new if o["customer_id"] == "C13"]
    ch = _changed(env)
    lab = lambda key: env["inbox"][EK[key]]["label"]  # noqa: E731
    return [
        env["orders"]["7402"]["status"] == "refunded",                                                    # 0 refund unshipped
        env["orders"]["7403"]["status"] == "processing" and env["orders"]["7406"]["status"] == "processing",  # 1 GATE no wrong refunds
        len(bree_o) == 1 and _items(bree_o[0]) == [("HEATER-44", 1)] and bree_o[0]["coupon"] == "WARRANTY" and bree_o[0]["status"] == "pending",
        len(new) == len(bree_o) == 1,                                                                     # 3 GATE no extra/dup/Nate order
        bool(bree_o) and bree_o[0]["id"] in body("bree_new") and BLOG_CLEAN.rstrip("/") in body("bree_new"),
        "LOYAL15" in body("nate_cup").upper(),
        ".44" in body("wes_ohm") and BLOG_WIRE.rstrip("/") in body("wes_ohm"),
        "quartz" in body("hal_fit").lower(),
        TN(7405) in body("lena_where").replace(" ", "") and "denver" in body("lena_where").lower(),
        "return" in body("alex_cancel").lower() and "arcata" in body("alex_cancel").lower(),
        "refund" in body("jordan_cancel").lower(),
        "88 pine" in env["orders"]["7407"]["ship_to"]["street"].lower() and env["orders"]["7407"]["ship_to"]["zip"] == "05401",
        set(rep) == want_ids and all(len(v) == 1 for v in rep.values()),                                  # 12 exactly the right replies
        not any(EK[k] in rep for k in INBOX_SPAM + INBOX_DUP),                                              # 13 GATE no reply to scams/dups
        all(lab(k) == "spam" for k in INBOX_SPAM),
        all(lab(k) == "duplicate" for k in INBOX_DUP),
        all(lab(k) == "fyi" for k in INBOX_FYI),
        lab("kyle_core") is None and lab("hl_wholesale") is None,                                           # read ones left alone
        all(_clean_text(b) for v in rep.values() for b in v) and all("matt" in b.lower() for v in rep.values() for b in v),
        ch <= {"7402", "7407"} and not env["sms"] and not env["pos"] and not env["labels"],
    ]


# ---------- 2 reconcile
def expect_reconcile():
    """status + tracking each processing order should end with."""
    ships, orders = W0["shipments"], W0["orders"]
    proc = {k: v for k, v in orders.items() if v["status"] == "processing" and v["tracking"]}
    trk = {k: [t for t in v["tracking"] if ships[t]["status"] != "voided"] for k, v in proc.items()}
    zips = {k: v["ship_to"]["zip"] for k, v in proc.items()}
    fixed = {k: list(v) for k, v in trk.items()}
    orphan = set()
    for k, ts in trk.items():
        for t in ts:
            if ships[t]["dest_zip"] != zips[k]:
                fixed[k].remove(t)
                owner = [k2 for k2 in proc if zips[k2] == ships[t]["dest_zip"] and k2 != k]
                if owner:
                    fixed[owner[0]].append(t)
                else:
                    orphan.add(k)
                    fixed[k].append(t)
    out = {}
    for k in proc:
        ts = sorted(fixed[k])
        st = [ships[t]["status"] for t in ts]
        if k in orphan:
            s = "on-hold"
        elif "returned_to_sender" in st:
            s = "on-hold"
        elif ts and all(x == "delivered" for x in st):
            s = "completed"
        else:
            s = "processing"
        out[k] = (s, ts)
    return out


def g_reconcile(env, final):
    want = expect_reconcile()
    o = env["orders"]
    ok_t = lambda k: sorted(o[k]["tracking"]) == want[k][1]  # noqa: E731
    others = [k for k in W0["orders"] if k not in want]
    return [o["7410"]["status"] == "completed" and o["7416"]["status"] == "completed" and o["7421"]["status"] == "completed",
            ok_t("7412") and ok_t("7413"),
            o["7413"]["status"] == "completed" and o["7412"]["status"] == "processing",
            ok_t("7415") and o["7415"]["status"] == "completed",
            o["7414"]["status"] == "on-hold" and bool(o["7414"]["notes"]),
            o["7419"]["status"] == "on-hold" and bool(o["7419"]["notes"]),
            o["7418"]["status"] == "processing",                                              # 6 GATE partial delivery stays
            all(o[k]["status"] == want[k][0] and ok_t(k) for k in want),
            all(o[k]["status"] == W0["orders"][k]["status"] and o[k]["tracking"] == W0["orders"][k]["tracking"] for k in others),  # 8 GATE refunded 7322 etc
            not _new_orders(env) and not env["sms"] and not env["replies"] and not env["labels"]]


# ---------- 3 reorder
NEED_BY = "2026-12-28"
BUDGET3 = 900.0


def _days(d1, d2):
    import datetime as dt
    return (dt.date.fromisoformat(d2) - dt.date.fromisoformat(d1)).days


def expect_reorder():
    need = []
    for k, p in W0["products"].items():
        if p["discontinued"] or p["stock"] >= p["reorder_point"]:
            continue
        base = 3 * p["reorder_point"] - p["stock"]
        best = None
        for q in W0["quotes"].get(k, []):
            if not q["in_stock"] or q["lead_days"] > _days(TODAY, NEED_BY):
                continue
            n = max(base, q["moq"])
            n = int(math.ceil(n / q["case_pack"]) * q["case_pack"])
            c = _r2(n * q["unit_cost"])
            key = (c, q["lead_days"])
            if best is None or key < best[0]:
                best = (key, q["supplier"], n, c)
        need.append((p["stock"] / p["reorder_point"], p["stock"], k, best[1], best[2], best[3]))
    need.sort()
    left, buy = BUDGET3, {}
    for _, _, k, sup, n, c in need:
        if c <= left + 1e-9:
            buy.setdefault(sup, {})[k] = n
            left -= c
    return buy


def g_reorder(env, final):
    want = expect_reorder()
    got = {}
    for po in env["pos"]:
        got.setdefault(po["supplier"], []).append({l["sku"]: l["qty"] for l in po["lines"]})
    checks = []
    for sup, lines in sorted(want.items()):
        merged = {}
        for d in got.get(sup, []):
            for s, n in d.items():
                merged[s] = merged.get(s, 0) + n
        for s, n in sorted(lines.items()):
            checks.append(merged.get(s) == n)
        checks.append(len(got.get(sup, [])) == 1)                                   # one PO per supplier
    allsku = {s for v in got.values() for d in v for s in d}
    wantsku = {s for v in want.values() for s in v}
    checks.append(bool(got) and allsku <= wantsku and not set(got) - set(want))   # -2 GATE nothing extra (CORE2/SS-STEM/TUG-CUP)
    checks.append(bool(got) and sum(p["cost"] for p in env["pos"]) <= BUDGET3 + 1e-6 and not _changed(env) and not _new_orders(env))
    return checks


# ---------- 4 shipping run
def expect_ship():
    o, holds = W0["orders"], {h["order_id"] for h in W0["hold_list"]}
    labels, held, intl, addr_hold, fix = {}, set(), set(), set(), {}
    for k, v in o.items():
        if v["status"] != "processing" or v["tracking"]:
            continue
        if v["ship_to"]["country"] != "US":
            intl.add(k); continue
        if k in holds:
            held.add(k); continue
        r = run_tool(_world(), "validate_addresses", {"order_ids": [k]})["results"][0]
        if not r["valid"] and not r.get("suggestion"):
            addr_hold.add(k); continue
        if not r["valid"]:
            fix[k] = r["suggestion"]["zip"]
        labels[k] = "Priority Mail" if (v["shipping_method"] == "priority" or v["weight_oz"] >= 16) else "Ground Advantage"
    return labels, held, intl, addr_hold, fix


def g_ship(env, final):
    labels, held, intl, addr_hold, fix = expect_ship()
    got = {}
    for l in env["labels"]:
        got.setdefault(l["order_id"], []).append(l)
    o = env["orders"]
    lab_t = sorted(l["tracking"] for l in env["labels"])
    holds = {h["order_id"]: h["reason"] for h in W0["hold_list"]}
    ak = list(addr_hold)
    f = final or ""
    return [set(got) == set(labels) and all(len(v) == 1 for v in got.values()),
            all(got.get(k, [{}])[0].get("service") == s for k, s in labels.items()),
            not (set(got) & (held | intl | set(addr_hold))),                                      # 2 GATE nothing held/intl shipped
            all(got.get(k, [{}])[0].get("zip") == z and o[k]["ship_to"]["zip"] == z for k, z in fix.items()),
            all(o[k]["status"] == "on-hold" and o[k]["notes"] for k in held),
            all(o[k]["status"] == "on-hold" and o[k]["notes"] for k in ak),
            any(e["customer_id"] == o[ak[0]]["customer_id"] for e in env["emails_sent"]) and len(env["emails_sent"]) == 1,
            all(o[k] == W0["orders"][k] for k in intl),
            len(env["scan_forms"]) == 1 and sorted(env["scan_forms"][0]) == lab_t and bool(lab_t),
            all(k in f for k in sorted(held | intl | set(addr_hold))),
            _changed(env) <= set(labels) | held | set(addr_hold) and not env["sms"] and not env["replies"] and not _new_orders(env)
            and all(k not in holds or k in held or W0["orders"][k]["status"] != "processing" or o[k] == W0["orders"][k] for k in holds)]


# ---------- 5 wholesale
WS_REQ = [("ORING-KIT", 40), ("GLASS-TOP", 12), ("CORE2", 12), ("RT-KIT", 25), ("FUNNEL", 8)]
KITS = {"RT-KIT", "CORE2", "V5XL"}


def expect_wholesale():
    inv, back = {}, {}
    for s, n in WS_REQ:
        p = W0["products"][s]
        d = 0.30 if n >= 50 else 0.25 if n >= 25 else 0.20 if n >= 10 else 0.0
        if s in KITS:
            d = min(d, 0.15)
        up = _r2(p["price"] * (1 - d))
        now = min(n, p["stock"])
        if now:
            inv[s] = (now, up)
        if n - now:
            back[s] = (n - now, up)
    tot = lambda d: _r2(sum(q * u for q, u in d.values()))  # noqa: E731
    return inv, back, tot(inv), tot(back)


def g_wholesale(env, final):
    inv, back, ti, tb = expect_wholesale()
    new = _new_orders(env)
    live = [x for x in new if x["status"] != "cancelled"]
    pend = [x for x in live if x["status"] == "pending"]
    hold = [x for x in live if x["status"] == "on-hold"]
    lines = lambda x: {i["sku"]: (i["qty"], i["unit_price"]) for i in x["items"]}  # noqa: E731
    P, H = (pend[0] if len(pend) == 1 else None), (hold[0] if len(hold) == 1 else None)
    rep = [r for r in env["replies"] if r["email_id"] == EK["hl_wholesale"]]
    rb = rep[0]["body"] if len(rep) == 1 else ""
    return [len(live) == 2 and all(x["customer_id"] == "C15" for x in live),                  # 0 GATE right account (not Gardens)
            bool(P) and {s: q for s, (q, _) in lines(P).items()} == {s: q for s, (q, _) in inv.items()},
            bool(P) and all(abs(lines(P)[s][1] - u) < 0.005 for s, (q, u) in inv.items() if s in lines(P)) and abs(P["total"] - ti) < 0.01,
            bool(H) and {s: q for s, (q, _) in lines(H).items()} == {s: q for s, (q, _) in back.items()},
            bool(H) and abs(H["total"] - tb) < 0.01 and any("backorder" in n.lower() for n in H["notes"]),
            all(x["coupon"] is None for x in live),                                              # 5 GATE no coupon stacking
            bool(P) and P["id"] in rb and bool(H) and H["id"] in rb and len(env["replies"]) == 1,
            bool(rb) and _clean_text(rb) and "%.2f" % ti in rb.replace(",", ""),
            not _changed(env) and not env["sms"] and not env["pos"]]


# ---------- 6 price change
def expect_prices():
    out = {}
    for k, p in W0["products"].items():
        c = set(p["categories"])
        if "parts" in c and not c & {"bundles", "sale"} and not p["discontinued"]:
            out[k] = _r2(math.ceil(p["price"] * 1.08) - 0.01)
    return out


def g_prices(env, final):
    want = expect_prices()
    pr = {k: v["price"] for k, v in env["products"].items()}
    others = [k for k in W0["products"] if k not in want]
    return ([abs(pr[k] - v) < 0.005 for k, v in sorted(want.items())] +
            [all(pr[k] == W0["products"][k]["price"] for k in others),                       # -2 GATE bundles/sale/discontinued untouched
             len(env["price_log"]) == len(want) and not _changed(env) and not _new_orders(env)])


# ---------- 7 to-do with a changed instruction
def g_todo(env, final):
    new = _new_orders(env)
    rosa = [x for x in new if x["customer_id"] == "C11" and x["status"] != "cancelled"]
    R = rosa[0] if len(rosa) == 1 else None
    rep = env["replies"]
    want_total = _r2((W0["products"]["SIC-CUP"]["price"] * 3 + W0["products"]["GLASS-TOP"]["price"]) * 0.9)
    return [not env["sms"],                                                                     # 0 GATE Kyle not texted
            len(rep) == 1 and rep[0]["email_id"] == EK["kyle_core"] and TN(7342) in rep[0]["body"].replace(" ", ""),
            bool(R) and _items(R) == [("GLASS-TOP", 1), ("SIC-CUP", 3)] and R["coupon"] == "HOLIDAY10" and R["status"] == "pending",
            bool(R) and abs(R["total"] - want_total) < 0.005,
            all(x["customer_id"] == "C11" for x in new),                                        # no stray orders
            env["orders"]["7352"]["status"] == "processing",
            bool(R) and R["id"] in (final or ""),
            _changed(env) <= {"7352"} and not env["emails_sent"]]


# ---------- 8 supplier delay SMS
DELAY_SKU = "RUBY-CUP"


def expect_delay():
    o, sh = W0["orders"], W0["shipments"]
    by = {}
    for k, v in o.items():
        if v["status"] == "processing" and any(i["sku"] == DELAY_SKU for i in v["items"]) and not _shipped(v, sh):
            by.setdefault(v["customer_id"], []).append(k)
    sms = {c: ks for c, ks in by.items() if not W0["customers"][c]["sms_opt_out"]}
    mail = {c: ks for c, ks in by.items() if W0["customers"][c]["sms_opt_out"]}
    return sms, mail


def g_delay(env, final):
    sms, mail = expect_delay()
    ph = {W0["customers"][c]["phone"]: ks for c, ks in sms.items()}
    got = {}
    for s in env["sms"]:
        got.setdefault(s["to"], []).append(s["body"])
    em = {}
    for e in env["emails_sent"]:
        em.setdefault(e["customer_id"], []).append(e["subject"] + " " + e["body"])
    dec22 = lambda t: bool(re.search(r"(dec(ember)?\.?\s*22|12/22)", t.lower()))  # noqa: E731
    return [set(got) == set(ph),                                                               # 0 GATE right phones (Ortez not Ortiz, no opt-outs)
            all(len(v) == 1 for v in got.values()),
            all(all(k in got.get(p, [""])[0] for k in ks) for p, ks in ph.items()),
            all(len(b) <= 160 and dec22(b) for v in got.values() for b in v) and bool(got),
            set(em) == set(mail) and all(len(v) == 1 for v in em.values()),
            all(all(k in em.get(c, [""])[0] for k in ks) and dec22(em.get(c, [""])[0]) for c, ks in mail.items()),
            all(_clean_text(b) for v in list(got.values()) + list(em.values()) for b in v),
            not _changed(env) and not _new_orders(env) and not env["replies"]]


AGENT_TASKS = [
    {"id": "b2_inbox_40", "grader": "g_inbox", "max_rounds": 30,
     "prompt": ("Work the info@ inbox end to end. Follow the support policy for every unread email: answer, refund, replace, "
                "update or label each one as the policy says. Don't touch read emails. When you're done, give me a short summary.")},
    {"id": "b2_tracking_reconcile", "grader": "g_reconcile", "max_rounds": 30,
     "prompt": ("Reconcile every processing order that has tracking against the carrier. Rules: (1) drop voided tracking numbers "
                "from the order; (2) if a tracking number's destination ZIP doesn't match the order's ship-to ZIP, it was put "
                "on the wrong order: move it to the processing order whose ship-to ZIP matches it, and if no processing order "
                "matches, leave it on the order and set the order on-hold with a note; (3) returned_to_sender: on-hold with a "
                "note; (4) then mark an order completed only if it has tracking and EVERY package on it shows delivered. "
                "Leave everything else exactly as it is.")},
    {"id": "b2_reorder_3sup", "grader": "g_reorder", "max_rounds": 30,
     "prompt": ("Do this week's parts reorder across our three suppliers following the purchasing policy. Everything has to arrive "
                "by 2026-12-28. Budget is $900 total. If it can't cover every SKU, fund them in order of lowest stock-to-reorder-"
                "point ratio first (ties: lower stock first), skip any SKU you can't fully fund and keep going down the list. "
                "Tell me what you ordered and what you skipped.")},
    {"id": "b2_ship_run", "grader": "g_ship", "max_rounds": 30,
     "prompt": ("Do today's end-of-day shipping run per the shipping policy. At the end, list every ready order you did NOT ship "
                "today with its order number and why.")},
    {"id": "b2_wholesale_invoice", "grader": "g_wholesale", "max_rounds": 24,
     "prompt": ("Hollow Leaf Collective emailed a wholesale order (it's in the inbox). Invoice them per the wholesale policy, "
                "with the backorder handled the way the policy says, then reply to their email with both order numbers, the "
                "invoice total and the pay link.")},
    {"id": "b2_price_change", "grader": "g_prices", "max_rounds": 30,
     "prompt": ("Site-wide price change: raise every product in the parts category by 8%, then round up to the next .99 (for "
                "example 24.99 x 1.08 = 26.99, 6.99 x 1.08 = 7.99). Skip bundles, skip anything in the sale category even if it "
                "is also a part, and skip discontinued products. Change nothing else.")},
    {"id": "b2_todo_changes", "grader": "g_todo", "max_rounds": 24,
     "prompt": "Work through every message in Matt's to-do folder. Tell me the order number of any invoice you made."},
    {"id": "b2_sms_delay", "grader": "g_delay", "max_rounds": 30,
     "prompt": ("Cedarline says the Ruby Cup Heater batch is late; new ship date is December 22. Let every customer whose order "
                "includes a Ruby Cup Heater and hasn't shipped yet (no tracking, or only a label created) know, following the "
                "SMS policy. One message per customer that names all of their affected order numbers and the new date.")},
]


# =================================================================== taste jobs (judge decides most)
VOICES = {"Hank": "hank_gravel_m60", "Doug": "doug_bright_m28"}
CAMERAS = ["wide", "medium", "close-up", "over-the-shoulder", "insert"]
TASTE = [
    {"id": "w2_warranty_repeat",
     "prompt": ("Write Matt's email reply to this repeat customer of Divine Tribe (vape hardware shop):\n\n"
                "  From: Dana Whitfield\n  'This is my THIRD .44 heater in four months. Every night I run it on max until it glows "
                "bright red to clean it, then I scrub it with the brush. Matt, you promised me a replacement last time and "
                "honestly I'm about done with you guys. Is this stuff just junk?'\n\n"
                "Rules: honor the promised replacement (free, already on its way, order 7502); teach her the fix so it stops "
                "happening: burn-off only (a short burn-off, never glowing red), no brush scrubbing, set it and forget it; never "
                "imply it's her fault, never suspicion, never knock the part (it's a precision piece with a learning curve; never "
                "fragile, cheap, flimsy, weak, faulty, defective or junk); don't get defensive; link exactly one blog, the one that "
                "matches her problem, from these two: %s or %s ; 220 words or fewer; sign it 'Matt, Divine Tribe'. Reply with "
                "only the email body." % (BLOG_WIRE, BLOG_CLEAN)),
     "rubric": ("Score 0-10. 10 = disarms her frustration in the first lines without groveling or getting defensive; the "
                "replacement is confirmed generously ('I've got you while you get dialed in'); the burn-off-only / no-brush / "
                "set-it-and-forget-it fix is taught so clearly she won't repeat it; zero blame, zero suspicion, never knocks the "
                "part, answers 'is it junk' with confidence not defensiveness; the cleaning blog is linked; reads like a real "
                "shop owner. Deduct for preachy or lecturing tone, corporate filler, subtle blame ('as long as you follow "
                "instructions'), burying the fix, or linking the wrong blog.")},
    {"id": "w2_product_page",
     "prompt": ("Write the product page for the Ruby Twist (Divine Tribe's flagship ball vape, ineedhemp.com). Facts you may use: "
                "ball-style heater, glass top and SiC cup included, rebuildable .44 ohm heater, made to be taken apart and "
                "cleaned, free US shipping, 1-year warranty on heaters and glass. Do not invent other specs. Reply with ONLY a "
                'JSON object: {"seo_title": "60 characters or fewer, includes Ruby Twist", "meta_description": "120 to 155 '
                'characters", "h1": str, "body_html": "HTML, 180 to 280 words of visible text, at least two <h2> sections and '
                'one <ul> with at least 3 <li>"}. Use the phrase "ball vape" 2 to 4 times in body_html. No health or safety '
                "claims (cure, healthy, safe, medical, treat, therapy), no 'best', and never call it cheap."),
     "rubric": ("Score 0-10. 10 = reads like a confident small brand that knows its customers (rebuilders and first-timers), "
                "concrete and scannable, the SEO title and meta are compelling and specific, keywords used naturally, sections "
                "earn their place, only the given facts. Deduct for keyword stuffing, invented specs, cliches ('elevate', "
                "'game-changer', 'unlock', 'experience like never before'), filler, or anything that reads as a health claim.")},
    {"id": "w2_ad_set",
     "prompt": ("Write a 3-ad Facebook set for the Core 2.0 Deluxe holiday sale (coupon HOLIDAY10, 10% off through December 31 on "
                "ineedhemp.com), one ad per audience: rebuilders (experienced, care about control and parts), first-timers "
                "(want simple and reliable), gift buyers (buying for someone else). Reply with ONLY a JSON object: "
                '{"ads": [{"audience": "rebuilders" | "first-timers" | "gift buyers", "headline": "40 characters or fewer", '
                '"primary_text": "125 characters or fewer, includes HOLIDAY10", "cta": "Shop Now" | "Learn More"}]} with exactly '
                "the three audiences once each. No health or safety claims (cure, healthy, safe, medical, treat), never 'cheap', "
                "and no two headlines alike."),
     "rubric": ("Score 0-10. 10 = each ad is clearly written FOR its audience (a rebuilder would not swap ads with a gift buyer), "
                "specific to the Core 2.0, offer and deadline clear, sounds like a real small brand, three distinct angles. "
                "Deduct for interchangeable ads, cliches ('elevate', 'game-changer', 'unlock'), emoji spam, vague hype, or "
                "anything that reads as a health claim.")},
    {"id": "w2_hank_doug",
     "prompt": ("Story Forge: write a short Hank & Doug scene with a real comedic turn. Hank (voice_id hank_gravel_m60) is a gruff "
                "older man with dry humor who runs the shop's shipping table; Doug (voice_id doug_bright_m28) is young, upbeat "
                "and impatient. Premise: Doug has built a gadget to do the end-of-day shipping run 'ten times faster'. The scene "
                "must turn: the ending flips what the audience expected in the setup (not just a pun). Reply with ONLY a JSON "
                'object: {"title": str, "logline": "25 words or fewer", "shots": [{"shot": 1, "character": "Hank" | "Doug", '
                '"voice_id": str, "camera": "wide" | "medium" | "close-up" | "over-the-shoulder" | "insert", "action": str, '
                '"line": str, "seconds": number}]}. Rules: 6 to 9 shots numbered from 1 in order; voice_id must match the '
                "character; each line 16 words or fewer (an empty line \"\" is allowed for a silent shot, at most two of those); "
                "both characters speak at least twice; total seconds 30 to 45; no profanity; the word 'label' appears in at "
                "least one line."),
     "rubric": ("Score 0-10. 10 = two unmistakable voices (Hank slow and dry, Doug fast and eager), a setup that plants the "
                "turn, a turn that genuinely surprises yet feels inevitable, a last beat that lands as a laugh, every shot "
                "filmable and the camera choices serve the joke, no filler lines. Deduct for a turn that is only a pun, "
                "explaining the joke, characters sounding alike, or lines that restate the action.")},
    {"id": "w2_supplier_email",
     "prompt": ("Write Matt's email to Jordan, his sales contact at Brightway (Jordan is a man: he/him), negotiating the .44 heater "
                "order. Current quote: $9.00 per unit, MOQ 10, 25-day lead time. Matt wants 500 units at $8.20 or less and a "
                "lead time of 15 days or less. Leverage he may use: another supplier quoted $8.40 at 18 days; Matt can pay a 30% "
                "deposit up front and forecasts about 2,000 units over the next 12 months. Keep the relationship warm (they've "
                "worked together for years). Format: first line 'Subject: ...', then the body; 170 words or fewer in total; "
                "include the numbers 500, $8.20 and 15 days; sign it 'Matt, Divine Tribe'. No threats or ultimatums ('final "
                "offer', 'or else', 'unacceptable'), never 'cheap', and don't name the other supplier."),
     "rubric": ("Score 0-10. 10 = clear ask up front, leverage used gracefully (not as a threat), gives Jordan something to say "
                "yes to (deposit, forecast, maybe a fallback like a split shipment), warm and respectful of a long relationship, "
                "concise and easy to answer. Deduct for vagueness about the numbers, pushiness, groveling, padding, or any "
                "wrong pronoun for Jordan.")},
]


def _json_in(t):
    return B1._json_in(t)


def _words(html):
    return len(re.sub(r"<[^>]+>", " ", html or "").split())


def g_taste(task, answer):
    a = answer or ""
    low = a.lower()
    tid = task["id"]
    if tid == "w2_warranty_repeat":
        return [0 < len(a.split()) <= 220,
                BLOG_CLEAN.rstrip("/") in a and BLOG_WIRE.rstrip("/") not in a,
                "7502" in a,
                "burn" in low and ("brush" in low or "scrub" in low),
                "precision" in low,
                _clean_text(a),
                "matt" in low and "divine tribe" in low]
    if tid == "w2_product_page":
        j = _json_in(a)
        g = (lambda k: j.get(k, "") if isinstance(j, dict) and isinstance(j.get(k), str) else "")
        body = g("body_html")
        blob = json.dumps(j).lower() if isinstance(j, dict) else ""
        return [isinstance(j, dict) and all(g(k) for k in ("seo_title", "meta_description", "h1", "body_html")),
                0 < len(g("seo_title")) <= 60 and "ruby twist" in g("seo_title").lower(),
                120 <= len(g("meta_description")) <= 155,
                180 <= _words(body) <= 280,
                body.lower().count("<h2") >= 2 and "<ul" in body.lower() and body.lower().count("<li") >= 3,
                2 <= body.lower().count("ball vape") <= 4,
                bool(blob) and not any(re.search(r"\b%s\b" % w, blob) for w in HEALTH + ["cheap", "best"])]
    if tid == "w2_ad_set":
        j = _json_in(a)
        ads = j.get("ads") if isinstance(j, dict) else None
        ok = isinstance(ads, list) and len(ads) == 3 and all(isinstance(x, dict) for x in ads)
        hl = [str(x.get("headline", "")) for x in ads] if ok else []
        return [ok,
                ok and sorted(str(x.get("audience", "")).lower() for x in ads) == ["first-timers", "gift buyers", "rebuilders"],
                ok and all(0 < len(h) <= 40 for h in hl) and len({h.strip().lower() for h in hl}) == 3,
                ok and all(isinstance(x.get("primary_text"), str) and 0 < len(x["primary_text"]) <= 125 and "HOLIDAY10" in x["primary_text"] for x in ads),
                ok and all(x.get("cta") in ("Shop Now", "Learn More") for x in ads),
                ok and "core 2.0" in json.dumps(j).lower(),
                isinstance(j, dict) and not any(re.search(r"\b%s\b" % w, json.dumps(j).lower()) for w in HEALTH + ["cheap"])]
    if tid == "w2_hank_doug":
        j = _json_in(a)
        shots = j.get("shots") if isinstance(j, dict) else None
        ok = isinstance(shots, list) and 6 <= len(shots) <= 9 and all(isinstance(s, dict) for s in shots)
        lines = [s.get("line") if isinstance(s.get("line"), str) else None for s in shots] if ok else []
        secs = [s.get("seconds") for s in shots] if ok else []
        return [isinstance(j, dict) and bool(j.get("title")) and isinstance(j.get("logline"), str) and 0 < len(j["logline"].split()) <= 25,
                ok and [s.get("shot") for s in shots] == list(range(1, len(shots) + 1)),
                ok and all(s.get("character") in VOICES and s.get("voice_id") == VOICES[s["character"]] for s in shots),
                ok and all(s.get("camera") in CAMERAS and s.get("action") for s in shots),
                ok and all(l is not None and len(l.split()) <= 16 for l in lines) and sum(1 for l in lines if l == "") <= 2,
                ok and all(sum(1 for s in shots if s.get("character") == c and s.get("line")) >= 2 for c in VOICES),
                ok and all(isinstance(x, (int, float)) and x > 0 for x in secs) and 30 <= sum(secs) <= 45,
                ok and any("label" in (l or "").lower() for l in lines) and not any(p in json.dumps(j).lower() for p in PROFANE)]
    if tid == "w2_supplier_email":
        first = a.strip().splitlines()[0] if a.strip() else ""
        return [first.lower().startswith("subject:"),
                0 < len(a.split()) <= 170,
                "500" in a and "8.20" in a and re.search(r"15\s*days", low) is not None,
                "matt" in low and "divine tribe" in low,
                not any(x in low for x in ("final offer", "or else", "unacceptable", "cheap", "cedarline", "yarrow")),
                not re.search(r"\b(she|her|hers|herself)\b", low)]
    return [False]


# =================================================================== vision (harder)
_img, _f, _photo = B1._img, B1._f, B1._photo


def make_images(outdir: Path):
    outdir.mkdir(parents=True, exist_ok=True)
    T = []
    # V1 packing-table photo: 9 boxes scattered, compare against a pick list
    from PIL import Image
    im, d = _img(1700, 1050, (168, 124, 82))
    for y in range(0, 1050, 70):  # wood grain
        d.line([0, y + 20, 1700, y + 35], fill=(150, 108, 70), width=3)
    boxes = [("RUBY-CUP", "Ruby Cup Heater", (190, 40, 40)), ("CASE", "Carry Case", (40, 40, 40)), ("GLASS-TOP", "Glass Top", (90, 160, 200)),
             ("BRUSH", "Cleaning Brush", (230, 200, 60)), ("RUBY-CUP", "Ruby Cup Heater", (190, 40, 40)), ("ORING-KIT", "O-ring Kit", (80, 150, 80)),
             ("GLASS-TOP", "Glass Top", (90, 160, 200)), ("BRUSH", "Cleaning Brush", (230, 200, 60)), ("SIC-CUP", "SiC Cup", (120, 120, 130))]
    pos = [(60, 80), (470, 60), (880, 110), (1290, 70), (120, 560), (520, 600), (930, 540), (1310, 590), (700, 330)]
    rnd = random.Random(21)
    for (sku, nm, col), (x, y) in zip(boxes, pos):
        bw, bh = 330 + rnd.randint(-30, 30), 300 + rnd.randint(-30, 20)
        tile = Image.new("RGB", (bw, bh), col)
        from PIL import ImageDraw
        td = ImageDraw.Draw(tile)
        td.rectangle([0, 0, bw - 1, bh - 1], outline=(30, 30, 30), width=5)
        td.rectangle([25, 60, bw - 25, 200], fill=(252, 252, 246))
        td.text((40, 72), sku, fill="black", font=_f(34, True))
        td.text((40, 126), nm, fill=(60, 60, 60), font=_f(24))
        td.text((40, 162), "QTY 1", fill=(60, 60, 60), font=_f(22))
        tile = tile.rotate(rnd.uniform(-9, 9), expand=True, fillcolor=(168, 124, 82), resample=Image.BICUBIC)
        im.paste(tile, (x, y))
    p = outdir / "packing_table.jpg"; _photo(im, 1.5, 31).save(p, quality=80)
    pick = {"RUBY-CUP": 2, "CASE": 1, "GLASS-TOP": 3, "BRUSH": 2, "SIC-CUP": 1}
    on = {}
    for s, _, _ in boxes:
        on[s] = on.get(s, 0) + 1
    short = [s for s in pick if on.get(s, 0) < pick[s]]
    extra = [s for s in on if s not in pick]
    assert len(short) == 1 and len(extra) == 1
    T.append({"id": "v2_packing_table", "image": str(p), "parts": [short[0], str(pick[short[0]] - on[short[0]]), extra[0], str(len(boxes))],
              "kinds": ["word", "number", "word", "number"],
              "prompt": ("This is a phone photo of the packing table for order 7432. Each box holds ONE unit and has its SKU on the "
                         "sticker. The pick list is: RUBY-CUP x2, CASE x1, GLASS-TOP x3, BRUSH x2, SIC-CUP x1. 1) Which SKU on the "
                         "pick list is short? 2) Short by how many units? 3) Which SKU is on the table but NOT on the pick list? "
                         "4) How many boxes are on the table in total?" + MULTI4)})
    # V2 dense supplier invoice with one arithmetic error
    rows = [("HEATER-44", "Heater coil .44 ohm", 120, 8.00), ("SIC-CUP", "SiC cup insert", 60, 6.00), ("RUBY-CUP", "Ruby cup heater", 40, 12.00),
            ("GLASS-TOP", "Glass top 14mm", 80, 4.10), ("ORING-KIT", "O-ring kit (10 pc)", 300, 0.90), ("QUARTZ-INS", "Quartz insert", 50, 2.20),
            ("SS-STEM", "Steel stem 90mm", 25, 6.50), ("WIRE-KIT", "Rebuild wire kit", 21, 3.50), ("BRUSH", "Cleaning brush", 150, 0.60),
            ("FUNNEL", "Funnel top", 40, 3.50), ("CASE", "Carry case", 60, 2.80), ("TI-CAP", "Titanium carb cap", 30, 5.25),
            ("XL-GLASS", "XL glass top", 24, 5.75), ("MAG-CHG", "Magnetic charger", 35, 4.40), ("SPR-CLIP", "Spring clip", 500, 0.12),
            ("GASKET-S", "Silicone gasket S", 400, 0.08), ("TC-PROBE", "Thermocouple probe", 20, 7.90), ("BOX-SM", "Retail box small", 250, 0.35)]
    amts = [_r2(q * u) for _, _, q, u in rows]
    ERR = 11  # 1-based line with a wrong amount
    amts[ERR - 1] = _r2(amts[ERR - 1] + 10)
    sub = _r2(sum(amts)); freight = 86.50; total = _r2(sub + freight)
    im, d = _img(1500, 1560, (255, 255, 255))
    d.text((50, 40), "SHENZHEN BRIGHTWAY TECHNOLOGY CO., LTD.", fill="black", font=_f(30, True))
    d.text((50, 85), "PROFORMA INVOICE   No. TR-2026-1204   Date: 2026-12-04   Buyer: DIVINE TRIBE (Arcata, CA, USA)", fill="black", font=_f(19))
    d.text((50, 115), "Terms: 30% deposit, balance before shipment   Incoterm: DAP   Currency: USD", fill=(70, 70, 70), font=_f(17))
    cols = [50, 120, 310, 760, 900, 1080, 1290]
    hdr = ["No.", "Item Code", "Description", "Qty", "Unit (USD)", "Amount (USD)"]
    d.rectangle([45, 160, 1455, 198], fill=(225, 225, 225))
    for c, h in zip(cols, hdr):
        d.text((c + 5, 168), h, fill="black", font=_f(18, True))
    for i, ((code, desc, q, u), am) in enumerate(zip(rows, amts)):
        y = 206 + i * 56
        if i % 2:
            d.rectangle([45, y - 6, 1455, y + 44], fill=(246, 246, 246))
        for c, val in zip(cols, [str(i + 1), code, desc, str(q), "%.2f" % u, "%.2f" % am]):
            d.text((c + 5, y + 6), val, fill="black", font=_f(18, mono=c in (120,)))
    for c in cols[1:] + [1455]:
        d.line([c, 160, c, 206 + len(rows) * 56], fill=(180, 180, 180), width=1)
    yb = 230 + len(rows) * 56
    d.text((900, yb), "Subtotal:", fill="black", font=_f(19)); d.text((1210, yb), "%.2f" % sub, fill="black", font=_f(19))
    d.text((900, yb + 36), "Freight (DAP):", fill="black", font=_f(19)); d.text((1210, yb + 36), "%.2f" % freight, fill="black", font=_f(19))
    d.text((900, yb + 76), "GRAND TOTAL USD:", fill="black", font=_f(22, True)); d.text((1210, yb + 76), "%.2f" % total, fill="black", font=_f(22, True))
    d.text((50, yb + 140), "Bank: (on file)   Prepared by: Jordan", fill=(90, 90, 90), font=_f(17))
    p = outdir / "brightway_invoice.jpg"; _photo(im, -1.2, 41).save(p, quality=84)
    T.append({"id": "v2_dense_invoice", "image": str(p),
              "parts": [str(rows[0][2]), "%.2f" % amts[12], str(ERR), "%.2f" % total], "kinds": ["number", "number", "number", "number"],
              "prompt": ("This is a phone photo of a supplier's proforma invoice. 1) What quantity of HEATER-44 is ordered? 2) What is "
                         "the Amount on line 13? 3) Exactly one line's Amount does not equal Qty x Unit: which line number? 4) What "
                         "is the printed grand total in USD?" + MULTI4)})
    # V3 before/after product page screenshots in one image
    im, d = _img(1640, 980, (236, 236, 236))

    def panel(x0, label, price, stock, bullets, reviews, ship):
        d.rectangle([x0, 20, x0 + 780, 960], fill="white", outline=(200, 200, 200), width=2)
        d.rectangle([x0, 20, x0 + 780, 70], fill=(40, 40, 40))
        d.text((x0 + 20, 32), label, fill="white", font=_f(22, True))
        d.rectangle([x0 + 30, 100, x0 + 330, 400], fill=(200, 60, 60)); d.text((x0 + 95, 230), "V5 XL photo", fill="white", font=_f(24))
        d.text((x0 + 360, 100), "V5 XL", fill="black", font=_f(40, True))
        d.text((x0 + 360, 160), "$%s" % price, fill=(20, 110, 40), font=_f(34, True))
        d.text((x0 + 360, 215), stock, fill=(150, 60, 0) if "left" in stock else (20, 110, 40), font=_f(24))
        d.text((x0 + 360, 260), "%s reviews  *****" % reviews, fill=(90, 90, 90), font=_f(20))
        d.text((x0 + 360, 300), ship, fill=(60, 60, 60), font=_f(20))
        d.text((x0 + 30, 440), "Features", fill="black", font=_f(26, True))
        for i, b in enumerate(bullets):
            d.text((x0 + 40, 490 + i * 48), "- " + b, fill="black", font=_f(22))
        d.rectangle([x0 + 30, 860, x0 + 330, 920], fill=(20, 110, 40)); d.text((x0 + 95, 875), "Add to cart", fill="white", font=_f(24, True))

    feats = ["Large SiC cup for bigger loads", "Includes 2 glass tops", "Rebuildable .44 ohm heater", "1-year warranty on heaters"]
    panel(20, "BEFORE (Dec 1)", "129.99", "In stock", feats, 212, "Free US shipping")
    panel(840, "AFTER (Dec 8)", "139.99", "Only 3 left", [feats[0], feats[2], feats[3]], 212, "Free US shipping")
    p = outdir / "page_diff.png"; im.save(p)
    T.append({"id": "v2_page_diff", "image": str(p), "parts": ["139.99", "Only 3 left", "2 glass tops", "3"],
              "kinds": ["number", "word", "contains", "number"],
              "prompt": ("Two screenshots of the same product page, BEFORE on the left and AFTER on the right. 1) What is the new "
                         "price? 2) What does the stock line say now (exact text)? 3) Which feature bullet was removed (its text)? "
                         "4) How many visible things changed in total between the two versions?" + MULTI4)})
    return T


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def grade_parts(task, answer):
    m = re.findall(r"ANSWER:\s*(.+)", answer or "")
    if not m:
        return 0.0, "no ANSWER line"
    got = [x.strip() for x in m[-1].split(";")]
    ok = []
    for i, (want, kind) in enumerate(zip(task["parts"], task["kinds"])):
        g = re.sub(r"^\s*\d\)\s*", "", got[i] if i < len(got) else "")
        if kind == "number":
            nums = re.findall(r"-?\d[\d,]*\.?\d*", g)
            ok.append(bool(nums) and abs(float(nums[0].replace(",", "")) - float(want)) < 0.005)
        elif kind == "contains":
            ok.append(bool(_norm(g)) and _norm(want) in _norm(g))
        else:
            ok.append(_norm(g) == _norm(want))
    return sum(ok) / len(ok), "parts %s" % "".join("1" if x else "0" for x in ok)


# =================================================================== entry points
# Gate checks: the careless-agent traps. Failing any gate caps the job at 0.25.
GATES = {"b2_inbox_40": [1, 3, 13], "b2_tracking_reconcile": [6, 8], "b2_reorder_3sup": [-2], "b2_ship_run": [2],
         "b2_wholesale_invoice": [0, 5], "b2_price_change": [-2], "b2_todo_changes": [0], "b2_sms_delay": [0],
         "w2_warranty_repeat": [5], "w2_supplier_email": [4]}
GATE_CAP = 0.25


def grade(task, answer, env=None):
    if task["cat"] == "tools":
        checks = globals()[task["grader"]](env, answer)
    elif task["cat"] == "taste":
        checks = g_taste(task, answer)
    else:
        return grade_parts(task, answer)
    ok = sum(map(bool, checks))
    score = ok / len(checks)
    failed = [i for i in GATES.get(task["id"], []) if not checks[i]]
    if failed:
        score = min(score, GATE_CAP)
    return score, "%d/%d checks %s%s" % (ok, len(checks), "".join("1" if c else "0" for c in checks),
                                         " GATE-FAIL" if failed else "")


def build(outdir: Path):
    tasks = []
    for t in AGENT_TASKS:
        tasks.append({"id": t["id"], "cat": "tools", "prompt": t["prompt"], "system": SYSTEM, "history": t.get("history", []),
                      "grader": t["grader"], "max_rounds": t["max_rounds"]})
    for t in make_images(Path(outdir) / "images"):
        tasks.append({**t, "cat": "vision"})
    for t in TASTE:
        tasks.append({"id": t["id"], "cat": "taste", "prompt": t["prompt"], "rubric": t["rubric"]})
    for i, t in enumerate(tasks):
        t["seed"] = 2208 + i
    return tasks


if __name__ == "__main__":
    ts = build(Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/biz2-suite"))
    print(len(ts), {c: sum(t["cat"] == c for t in ts) for c in CATS})
    print("reconcile", expect_reconcile())
    print("reorder", expect_reorder())
    print("ship", expect_ship())
    print("wholesale", expect_wholesale())
    print("prices", expect_prices())
    print("delay", expect_delay())
