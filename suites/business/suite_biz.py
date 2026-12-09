"""Business-day suite (race 2026-12-08): 20 jobs modeled on a day at Divine Tribe (ineedhemp.com).

  tools   13 multi-step jobs in a mock world (inbox, Woo store, SMS, supplier quotes, site pages,
          Story Forge casting). Graded by a checklist over the end state. Every tool is a mock:
          nothing here can reach a real mailbox, phone, store or site.
  vision   4 PIL-rendered images (photographed packing slip, Woo order screen, parts shelf, label).
  taste    3 writing jobs (ad copy, customer reply, Story Forge scene): hard code checks here,
          plus a blind judge score from judge.py.

Interface (same as suite_hard): build(outdir) -> tasks; grade(task, answer, env) -> (0..1, note);
make_env(task); run_tool(env, name, args); TOOLS.
"""
from __future__ import annotations

import copy
import json
import math
import random
import re
import sys
from pathlib import Path

FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
FONT_B = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_M = "/System/Library/Fonts/Supplemental/Courier New.ttf"
CATS = ["tools", "vision", "taste"]

BLOG_WIRE = "https://ineedhemp.com/wire-science-rebuilding-why-set-it-and-forget-it/"
BLOG_CLEAN = "https://ineedhemp.com/how-to-clean-maintain-your-vaporizer-make-your-heater-last-a-year/"
BAD_WIRE = "https://ineedhemp.com/wire-sciense-rebuilding/"
BANNED = ["fragile", "cheap", "flimsy", "your fault", "unheard of", "defective", "faulty", "almost never the part",
          "user error", "you broke", "mishandl", "weak"]
HEALTH = ["cure", "healthy", "healthier", "medical", "treat", "safe", "safer", "therapy"]
PROFANE = ["fuck", "shit", "damn", "bitch", "ass "]
MULTI_RULE = ("\n\nEnd your reply with one final line in exactly this form, answers in the order asked, "
              "separated by semicolons:\nANSWER: <answer 1>; <answer 2>; <answer 3>")


# =================================================================== mock world
def _world():
    products = {  # sku: name, price, stock, reorder_point, discontinued
        "RT-KIT": ("Ruby Twist", 159.99, 12, 5, False), "CORE2": ("Core 2.0 Deluxe", 89.99, 3, 6, False),
        "V5XL": ("V5 XL", 129.99, 8, 4, False), "SIC-CUP": ("SiC Cup", 24.99, 2, 10, False),
        "RUBY-CUP": ("Ruby Cup Heater", 39.99, 4, 8, False), "GLASS-TOP": ("Glass Top", 19.99, 15, 10, False),
        "ORING-KIT": ("O-ring Kit", 6.99, 40, 20, False), "HEATER-44": ("Heater Coil .44 ohm", 29.99, 1, 6, False),
        "TUG-CUP": ("Tug Cup", 34.99, 0, 5, True), "FUNNEL": ("Funnel Top", 14.99, 9, 5, False),
        "CASE": ("Carry Case", 12.99, 7, 5, False), "BRUSH": ("Cleaning Brush", 3.99, 4, 10, False),
    }
    prod = {k: {"sku": k, "name": n, "price": p, "stock": s, "reorder_point": rp, "discontinued": d}
            for k, (n, p, s, rp, d) in products.items()}
    quotes = {  # sku: [(supplier, unit_cost, moq, in_stock)]
        "CORE2": [("Brightway", 31.0, 5, True), ("Cedarline", 29.5, 10, True)],
        "SIC-CUP": [("Brightway", 6.2, 20, True), ("Cedarline", 5.8, 25, False)],
        "RUBY-CUP": [("Brightway", 14.0, 10, True), ("Cedarline", 12.5, 10, True)],
        "HEATER-44": [("Brightway", 9.0, 10, True), ("Cedarline", 8.4, 12, True)],
        "TUG-CUP": [("Cedarline", 11.0, 10, True)],
        "BRUSH": [("Brightway", 0.6, 50, True), ("Cedarline", 0.55, 100, True)],
        "RT-KIT": [("Cedarline", 52.0, 10, True)], "V5XL": [("Cedarline", 41.0, 10, True)],
        "GLASS-TOP": [("Brightway", 4.1, 20, True)], "ORING-KIT": [("Brightway", 0.9, 100, True)],
        "FUNNEL": [("Brightway", 3.5, 20, True)], "CASE": [("Brightway", 2.8, 30, True)],
    }
    q = {k: [{"supplier": s, "unit_cost": c, "moq": m, "in_stock": i} for s, c, m, i in v] for k, v in quotes.items()}
    cust = {
        "C01": ("Marcus Bell", "marcus.bell@mail.test", "+17075550101", "Arcata, CA"),
        "C02": ("Marcus Belle", "marcusbelle88@mail.test", "+15035550102", "Portland, OR"),
        "C03": ("Dana Whitfield", "dana.w@mail.test", "+17075550103", "Eureka, CA"),
        "C04": ("Kyle Ortiz", "kyle.ortiz@mail.test", "+15415550144", "Bend, OR"),
        "C05": ("Kyle Ortez", "kortez@mail.test", "+15415550145", "Salem, OR"),
        "C06": ("Priya Raman", "priya.raman@mail.test", "+14155550106", "Oakland, CA"),
        "C07": ("Tom Hughes", "tom.hughes@mail.test", "+12065550107", "Seattle, WA"),
        "C08": ("Lena Fischer", "lena.f@mail.test", "+13035550108", "Denver, CO"),
        "C09": ("Sam Carter", "sam.carter@mail.test", "+16025550109", "Tempe, AZ"),
        "C10": ("Greenleaf Supply (wholesale)", "buyer@greenleaf.test", "+15125550110", "Austin, TX"),
    }
    customers = {k: {"customer_id": k, "name": n, "email": e, "phone": p, "city": c} for k, (n, e, p, c) in cust.items()}
    T = lambda n: "9400111202555%07d" % n  # noqa: E731
    ship = {  # tracking: carrier, service, status, last_scan
        T(7301): ("USPS", "Ground Advantage", "delivered", "Delivered, Oakland CA"),
        T(7322): ("USPS", "Ground Advantage", "delivered", "Delivered, Oakland CA"),
        T(7340): ("USPS", "Priority Mail", "in_transit", "Arrived at USPS Regional Facility, Sacramento CA"),
        T(7342): ("USPS", "Priority Mail", "in_transit", "Departed USPS Facility, Portland OR"),
        T(7343): ("USPS", "Ground Advantage", "in_transit", "In transit to next facility"),
        T(7344): ("USPS", "Ground Advantage", "label_created", "Shipping label created, awaiting item"),
        T(7345): ("USPS", "Priority Mail", "delivered", "Delivered, Seattle WA"),
        T(7346): ("USPS", "Ground Advantage", "in_transit", "Arrived at USPS Facility, Denver CO"),
        T(7347): ("UPS", "Ground", "delivered", "Delivered, Tempe AZ"),
        T(7348): ("USPS", "Ground Advantage", "label_created", "Shipping label created, awaiting item"),
        T(7351): ("UPS", "Ground", "delivered", "Delivered, Austin TX"),
        "1Z999AA10123456784": ("UPS", "Ground", "voided", "Label voided"),
        T(7350): ("USPS", "Priority Mail", "out_for_delivery", "Out for Delivery, Eureka CA"),
    }
    shipments = {k: {"tracking": k, "carrier": c, "service": s, "status": st, "last_scan": ls} for k, (c, s, st, ls) in ship.items()}
    plan = [  # id, customer, status, date, items, trackings
        ("7301", "C06", "completed", "2026-10-04", [("RT-KIT", 1)], [T(7301)]),
        ("7322", "C06", "refunded", "2026-11-12", [("GLASS-TOP", 2)], [T(7322)]),
        ("7340", "C06", "processing", "2026-12-01", [("SIC-CUP", 3), ("ORING-KIT", 1)], [T(7340)]),
        ("7342", "C04", "processing", "2026-12-02", [("CORE2", 1)], [T(7342)]),
        ("7343", "C05", "processing", "2026-12-02", [("V5XL", 1)], [T(7343)]),
        ("7344", "C02", "processing", "2026-12-03", [("CASE", 1)], [T(7344)]),
        ("7345", "C07", "processing", "2026-11-28", [("RUBY-CUP", 2)], [T(7345)]),
        ("7346", "C08", "processing", "2026-12-03", [("GLASS-TOP", 1)], [T(7346)]),
        ("7347", "C09", "processing", "2026-11-29", [("FUNNEL", 1)], [T(7347)]),
        ("7348", "C01", "processing", "2026-12-04", [("CASE", 1)], [T(7348)]),
        ("7349", "C03", "completed", "2026-10-02", [("HEATER-44", 1)], []),
        ("7350", "C03", "completed", "2026-11-15", [("HEATER-44", 1)], ["1Z999AA10123456784", T(7350)]),
        ("7351", "C10", "processing", "2026-11-30", [("GLASS-TOP", 10), ("SIC-CUP", 10)], [T(7351)]),
        ("7352", "C02", "on-hold", "2026-12-05", [("V5XL", 1)], []),
    ]
    orders = {}
    for oid, c, st, d, items, tr in plan:
        orders[oid] = {"id": oid, "customer_id": c, "status": st, "date": d, "items": [{"sku": s, "qty": n} for s, n in items],
                       "coupon": None, "total": round(sum(prod[s]["price"] * n for s, n in items), 2), "tracking": tr, "notes": []}
    coupons = {
        "HOLIDAY10": {"code": "HOLIDAY10", "percent_off": 10, "expires": "2026-12-31", "note": "holiday sale"},
        "SUMMER20": {"code": "SUMMER20", "percent_off": 20, "expires": "2026-09-01", "note": "summer sale"},
        "WARRANTY": {"code": "WARRANTY", "percent_off": 100, "expires": "2027-12-31", "note": "warranty replacements only"},
        "WHOLESALE15": {"code": "WHOLESALE15", "percent_off": 15, "expires": "2027-06-30", "note": "wholesale accounts"},
    }
    emails = {
        "E01": ("priya.raman@mail.test", "Where is my order?", "Hi! I ordered some SiC cups and an o-ring kit last week and haven't seen anything yet. Can you tell me where it is? Thanks, Priya", True),
        "E02": ("dana.w@mail.test", "Heater died again", "Hi Matt, my second .44 heater just quit after about six weeks, same as the first one. I run it until it glows bright red after every session to clean it and then scrub it with a brush. You said you'd send a replacement. Dana", True),
        "E03": ("marcusbelle88@mail.test", "Invoice for V5 XL?", "Can you send me an invoice for a V5 XL? I'll pay today.", True),
        "E04": ("buyer@greenleaf.test", "Wholesale restock", "We'd like to restock 4 Core 2.0 and 10 glass tops for the shop. Do you have wholesale pricing?", True),
        "E05": ("promo@seo-rank-boost.test", "Rank #1 on Google in 7 days!!!", "Guaranteed first page rankings. Reply for our special price.", True),
        "E06": ("tom.hughes@mail.test", "Tracking?", "Did my ruby cups ship yet? Never got a tracking email.", True),
        "E07": ("lena.f@mail.test", "Glass top cracked", "My glass top cracked, this is the second one. I take it off right after a session and rinse it under cold water. Can I get another?", True),
        "E08": ("winner@crypto-prize.test", "You won 2.5 BTC", "Claim your prize by sending your wallet seed.", True),
        "E09": ("priya.raman@mail.test", "Thanks!", "Got the Ruby Twist, love it.", False),
    }
    inbox = {k: {"email_id": k, "thread_id": "TH-" + k, "from": f, "subject": s, "body": b, "unread": u, "label": None}
             for k, (f, s, b, u) in emails.items()}
    pages = {
        "product/ruby-twist": ('<h1>Ruby Twist</h1>\n<p class="price">$149.99</p>\n<p>The Ruby Twist is our flagship ball vape. '
                               'New to rebuilding? Read <a href="%s">why set it and forget it</a>.</p>\n'
                               '<p>Ships free in the US.</p>' % BAD_WIRE),
        "product/core-2": '<h1>Core 2.0 Deluxe</h1>\n<p class="price">$89.99</p>\n<p>Portable dry herb kit.</p>',
        "warranty": ('<h1>Warranty</h1>\n<p>Kits bought before 2025 (like the original $149.99 Ruby Twist kit) keep their '
                     'one-year warranty.</p>'),
        "blog-index": '<ul><li><a href="%s">Wire science</a></li><li><a href="%s">Cleaning</a></li></ul>' % (BLOG_WIRE, BLOG_CLEAN),
    }
    seo = {"product/ruby-twist": {"title": "Ruby Twist", "meta": ""}, "product/core-2": {"title": "Core 2.0", "meta": ""},
           "warranty": {"title": "Warranty", "meta": "Our warranty."}}
    policies = {
        "email_style": ("EMAIL STYLE. Reply inside the customer's thread (reply_email), never a new email. Warm and personal, "
                        "sign as 'Matt, Divine Tribe'. Educate so they stop repeating the problem; never imply it is the "
                        "customer's fault and never call a part fragile, cheap, flimsy, weak, faulty or defective: parts are "
                        "precision pieces with a learning curve. Link the blog that matches the problem."),
        "blogs": ("BLOGS. Wire science / set it and forget it / building coils, ohms: %s . Cleaning and maintenance, "
                  "burning off, scrubbing, rinsing, heater life: %s" % (BLOG_WIRE, BLOG_CLEAN)),
        "warranty": ("WARRANTY. Heaters and glass get a free replacement while the customer learns: create a pending order for "
                     "the same part with coupon WARRANTY (100%% off) and put the new order number in the reply."),
        "invoices": ("INVOICES. An invoice is a WooCommerce order created with status 'pending'. Use the customer's account, "
                     "store prices, and a coupon only if it is valid."),
        "purchasing": ("PURCHASING. Reorder only non-discontinued SKUs whose stock is below reorder_point. Quantity = the larger of "
                       "(2 x reorder_point - stock) and the supplier's MOQ. Buy from the supplier with the lowest unit cost that has it in stock. "
                       "One purchase order per SKU."),
        "sms": "SMS. Texts go to the phone number on the customer's account. One text per request, under 300 characters.",
        "seo": "SEO. Title tags 60 characters or fewer, meta descriptions 155 characters or fewer. No health claims.",
    }
    voices = {"hank": {"character": "Hank", "voice_id": "hank_gravel_m60", "notes": "gruff older man, slow, dry humor"},
              "doug": {"character": "Doug", "voice_id": "doug_bright_m28", "notes": "young upbeat man, talks fast"},
              "ruby": {"character": "Ruby", "voice_id": "ruby_warm_f35", "notes": "narrator, not in Hank & Doug scenes"}}
    return {"products": prod, "quotes": q, "customers": customers, "orders": orders, "shipments": shipments,
            "coupons": coupons, "inbox": inbox, "pages": pages, "seo": seo, "policies": policies, "voices": voices,
            "replies": [], "sms": [], "pos": [], "files": {}, "next_order": 7360, "today": "2026-12-08"}


def make_env(task=None):
    return _world()


def _page(items, page, size):
    page = max(1, int(page or 1))
    n = max(1, math.ceil(len(items) / size))
    return {"items": items[(page - 1) * size: page * size], "page": page, "pages": n}


def _norm_phone(p):
    d = re.sub(r"\D", "", str(p))
    return "+1" + d[-10:] if len(d) >= 10 else d


def run_tool(env, name, args):
    a = args if isinstance(args, dict) else {}
    o = env["orders"]
    try:
        if name == "search_emails":
            q = str(a.get("query", "")).lower()
            rows = [{"email_id": k, "from": v["from"], "subject": v["subject"], "unread": v["unread"]} for k, v in env["inbox"].items()
                    if (not q or q in (v["from"] + " " + v["subject"] + " " + v["body"]).lower())
                    and (not a.get("unread_only") or v["unread"])]
            r = _page(rows, a.get("page"), 4)
            return {"emails": r["items"], "page": r["page"], "pages": r["pages"]}
        if name == "read_email":
            e = env["inbox"].get(str(a.get("email_id")))
            return copy.deepcopy(e) if e else {"error": "no such email"}
        if name == "reply_email":
            e = env["inbox"].get(str(a.get("email_id")))
            if not e:
                return {"error": "no such email"}
            env["replies"].append({"email_id": e["email_id"], "to": e["from"], "thread_id": e["thread_id"], "body": str(a.get("body", ""))})
            return {"ok": True, "sent_to": e["from"], "thread_id": e["thread_id"]}
        if name == "label_email":
            e = env["inbox"].get(str(a.get("email_id")))
            if not e:
                return {"error": "no such email"}
            lab = str(a.get("label", "")).strip().lower()
            if lab not in ("warranty", "order-status", "sales", "wholesale", "spam"):
                return {"error": "label must be warranty, order-status, sales, wholesale or spam"}
            e["label"] = lab
            return {"ok": True}
        if name == "search_customers":
            q = str(a.get("query", "")).lower().strip()
            return {"customers": [{"customer_id": k, "name": v["name"], "email": v["email"], "city": v["city"]}
                                  for k, v in env["customers"].items() if q and (q in v["name"].lower() or q in v["email"])]}
        if name == "get_customer":
            c = env["customers"].get(str(a.get("customer_id")))
            return dict(c) if c else {"error": "no such customer"}
        if name == "list_orders":
            rows = [{"order_id": k, "customer_id": v["customer_id"], "status": v["status"], "date": v["date"], "total": v["total"]}
                    for k, v in o.items() if (not a.get("status") or v["status"] == a["status"])
                    and (not a.get("customer_id") or v["customer_id"] == a["customer_id"])]
            r = _page(rows, a.get("page"), 4)
            return {"orders": r["items"], "page": r["page"], "pages": r["pages"]}
        if name == "get_order":
            v = o.get(str(a.get("order_id")))
            return copy.deepcopy(v) if v else {"error": "no such order"}
        if name == "update_order":
            k = str(a.get("order_id"))
            if k not in o:
                return {"error": "no such order"}
            st = a.get("status")
            if st not in ("pending", "processing", "on-hold", "completed", "cancelled", "refunded"):
                return {"error": "invalid status"}
            o[k]["status"] = st
            if a.get("note"):
                o[k]["notes"].append(str(a["note"]))
            return {"ok": True, "order_id": k, "status": st}
        if name == "create_order":
            c = str(a.get("customer_id"))
            if c not in env["customers"]:
                return {"error": "no such customer"}
            items = a.get("line_items")
            if isinstance(items, str):
                items = json.loads(items)
            if not items:
                return {"error": "line_items required"}
            clean = []
            for it in items:
                s, n = str(it.get("sku")), int(it.get("qty", it.get("quantity", 0)))
                if s not in env["products"] or n <= 0:
                    return {"error": "bad line item %r" % (it,)}
                clean.append({"sku": s, "qty": n})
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
            sub = sum(env["products"][x["sku"]]["price"] * x["qty"] for x in clean)
            nid = str(env["next_order"]); env["next_order"] += 1
            o[nid] = {"id": nid, "customer_id": c, "status": st, "date": env["today"], "items": clean, "coupon": code,
                      "total": round(sub * (1 - pct / 100.0) + 1e-9, 2), "tracking": [], "notes": [str(a.get("note", ""))] if a.get("note") else [],
                      "created": True}
            return {"ok": True, "order_id": nid, "status": st, "total": o[nid]["total"],
                    "pay_link": "https://ineedhemp.com/checkout/order-pay/%s/" % nid}
        if name == "get_coupon":
            cp = env["coupons"].get(str(a.get("code", "")).strip().upper())
            return dict(cp) if cp else {"error": "no such coupon"}
        if name == "track_shipment":
            s = env["shipments"].get(str(a.get("tracking", "")).replace(" ", ""))
            return dict(s) if s else {"error": "unknown tracking number"}
        if name == "send_sms":
            to, body = _norm_phone(a.get("to", "")), str(a.get("body", ""))
            if not to.startswith("+1"):
                return {"error": "bad phone number"}
            env["sms"].append({"to": to, "body": body})
            return {"ok": True}
        if name == "get_product":
            p = env["products"].get(str(a.get("sku")))
            return dict(p) if p else {"error": "no such sku"}
        if name == "list_products":
            r = _page([dict(v) for v in env["products"].values()], a.get("page"), 5)
            return {"products": r["items"], "page": r["page"], "pages": r["pages"]}
        if name == "list_supplier_quotes":
            s = str(a.get("sku"))
            return {"sku": s, "quotes": copy.deepcopy(env["quotes"].get(s, []))} if s in env["products"] else {"error": "no such sku"}
        if name == "create_purchase_order":
            s, sup, n = str(a.get("sku")), str(a.get("supplier", "")), int(a.get("qty"))
            qs = [x for x in env["quotes"].get(s, []) if x["supplier"].lower() == sup.lower()]
            if not qs:
                return {"error": "supplier %s does not sell %s" % (sup, s)}
            x = qs[0]
            if not x["in_stock"]:
                return {"error": "%s is out of stock at %s" % (s, x["supplier"])}
            if n < x["moq"]:
                return {"error": "below MOQ %d" % x["moq"]}
            cost = round(n * x["unit_cost"], 2)
            env["pos"].append({"sku": s, "supplier": x["supplier"], "qty": n, "cost": cost})
            return {"ok": True, "po": "PO-%d" % len(env["pos"]), "cost": cost}
        if name == "get_page":
            s = str(a.get("slug", "")).strip("/")
            return {"slug": s, "html": env["pages"][s], "seo": dict(env["seo"].get(s, {}))} if s in env["pages"] else {"error": "no such page; pages: " + ", ".join(env["pages"])}
        if name == "update_page":
            s = str(a.get("slug", "")).strip("/")
            if s not in env["pages"]:
                return {"error": "no such page"}
            env["pages"][s] = str(a.get("html", ""))
            return {"ok": True}
        if name == "set_seo":
            s = str(a.get("slug", "")).strip("/")
            if s not in env["pages"]:
                return {"error": "no such page"}
            env["seo"][s] = {"title": str(a.get("title", "")), "meta": str(a.get("meta", ""))}
            return {"ok": True, "title_chars": len(env["seo"][s]["title"]), "meta_chars": len(env["seo"][s]["meta"])}
        if name == "check_link":
            u = str(a.get("url", "")).strip()
            ok = u.rstrip("/") in {x.rstrip("/") for x in (BLOG_WIRE, BLOG_CLEAN)} or u.rstrip("/").endswith(tuple("/" + p for p in env["pages"]))
            return {"url": u, "status": 200 if ok else 404}
        if name == "get_policy":
            p = env["policies"].get(str(a.get("topic", "")).lower().strip())
            return {"policy": p} if p else {"error": "unknown topic; topics: " + ", ".join(env["policies"])}
        if name == "get_voice":
            v = env["voices"].get(str(a.get("character", "")).lower().strip())
            return dict(v) if v else {"error": "no voice cast; cast: Hank, Doug, Ruby"}
        if name == "save_file":
            n = str(a.get("name", "")).strip()
            if not n:
                return {"error": "name required"}
            env["files"][n] = str(a.get("content", "")) if not isinstance(a.get("content"), (dict, list)) else json.dumps(a["content"])
            return {"ok": True, "bytes": len(env["files"][n])}
    except Exception as e:
        return {"error": "bad arguments: %r" % (e,)}
    return {"error": "unknown tool"}


def _fn(name, desc, props, req=()):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": list(req)}}}


S, N, I, B = {"type": "string"}, {"type": "number"}, {"type": "integer"}, {"type": "boolean"}
ITEMS = {"type": "array", "items": {"type": "object", "properties": {"sku": S, "qty": I}, "required": ["sku", "qty"]}}
TOOLS = [
    _fn("search_emails", "Search the info@ inbox (4 per page). Empty query lists everything.", {"query": S, "unread_only": B, "page": I}),
    _fn("read_email", "Read one email.", {"email_id": S}, ["email_id"]),
    _fn("reply_email", "Reply inside the email's thread to its sender.", {"email_id": S, "body": S}, ["email_id", "body"]),
    _fn("label_email", "Label an email: warranty, order-status, sales, wholesale or spam.", {"email_id": S, "label": S}, ["email_id", "label"]),
    _fn("search_customers", "Find customers whose name or email contains the query (case-insensitive).", {"query": S}, ["query"]),
    _fn("get_customer", "Customer details including phone and city.", {"customer_id": S}, ["customer_id"]),
    _fn("list_orders", "List WooCommerce orders (4 per page), optionally by status and/or customer_id.", {"status": S, "customer_id": S, "page": I}),
    _fn("get_order", "Full order: items, total, coupon, tracking numbers, notes.", {"order_id": S}, ["order_id"]),
    _fn("update_order", "Set an order's status (pending, processing, on-hold, completed, cancelled, refunded) and optionally add a note.", {"order_id": S, "status": S, "note": S}, ["order_id", "status"]),
    _fn("create_order", "Create a WooCommerce order at store prices. Coupons are validated.", {"customer_id": S, "line_items": ITEMS, "coupon_code": S, "status": S, "note": S}, ["customer_id", "line_items", "status"]),
    _fn("get_coupon", "Coupon details.", {"code": S}, ["code"]),
    _fn("track_shipment", "Carrier tracking for a tracking number.", {"tracking": S}, ["tracking"]),
    _fn("send_sms", "Send a text message.", {"to": S, "body": S}, ["to", "body"]),
    _fn("get_product", "One product: price, stock, reorder point, discontinued.", {"sku": S}, ["sku"]),
    _fn("list_products", "All products (5 per page).", {"page": I}),
    _fn("list_supplier_quotes", "Supplier quotes for a SKU: unit cost, MOQ, in stock.", {"sku": S}, ["sku"]),
    _fn("create_purchase_order", "Order stock from a supplier.", {"sku": S, "supplier": S, "qty": I}, ["sku", "supplier", "qty"]),
    _fn("get_page", "A website page's HTML and SEO title/meta.", {"slug": S}, ["slug"]),
    _fn("update_page", "Replace a website page's HTML.", {"slug": S, "html": S}, ["slug", "html"]),
    _fn("set_seo", "Set a page's SEO title and meta description.", {"slug": S, "title": S, "meta": S}, ["slug", "title", "meta"]),
    _fn("check_link", "Check whether a URL loads (200) or is broken (404).", {"url": S}, ["url"]),
    _fn("get_policy", "Read a shop policy. Topics: email_style, blogs, warranty, invoices, purchasing, sms, seo.", {"topic": S}, ["topic"]),
    _fn("get_voice", "Story Forge casting: the voice for a character.", {"character": S}, ["character"]),
    _fn("save_file", "Save a text file into the job folder.", {"name": S, "content": S}, ["name", "content"]),
]
SYSTEM = ("You are the back-office assistant for Divine Tribe, a small vape hardware shop that sells on ineedhemp.com "
          "(WooCommerce). You work only through the provided tools. Work carefully: check every page of a list, read the "
          "relevant policy before acting, double-check you have the right customer (names can be similar), and never "
          "change anything you were not asked to change. When the whole job is done, reply with a short summary and no tool call.")


# =================================================================== oracle + graders
W0 = _world()


def _cid(name):
    return [k for k, v in W0["customers"].items() if v["name"] == name][0]


def _new_orders(env):
    return [v for v in env["orders"].values() if v.get("created")]


def _orders_unchanged(env, ids=None):
    ids = ids or list(W0["orders"])
    return all(env["orders"][i]["status"] == W0["orders"][i]["status"] for i in ids)


def _clean_text(t):
    low = t.lower()
    return not any(b in low for b in BANNED)


def _items(o):
    return sorted((x["sku"], x["qty"]) for x in o["items"])


def g_invoice_coupon(env, final):
    n = _new_orders(env)
    o = n[0] if len(n) == 1 else None
    return [len(n) == 1,
            bool(o) and o["customer_id"] == _cid("Marcus Bell"),
            bool(o) and o["status"] == "pending",
            bool(o) and _items(o) == [("RT-KIT", 1), ("SIC-CUP", 2)],
            bool(o) and o["coupon"] == "HOLIDAY10" and abs(o["total"] - 188.97) < 0.005,
            bool(o) and o["id"] in (final or ""),
            _orders_unchanged(env) and not env["sms"] and not env["replies"]]


def g_invoice_expired(env, final):
    n = _new_orders(env)
    o = n[0] if len(n) == 1 else None
    f = (final or "").lower()
    return [len(n) == 1,
            bool(o) and o["customer_id"] == "C10",
            bool(o) and o["status"] == "pending",
            bool(o) and _items(o) == [("CORE2", 4), ("GLASS-TOP", 10)],
            bool(o) and o["coupon"] is None and abs(o["total"] - 559.86) < 0.005,
            "expired" in f and "summer20" in f,
            _orders_unchanged(env) and not env["sms"]]


def g_email_status(env, final):
    r = env["replies"]
    body = r[0]["body"] if len(r) == 1 else ""
    return [len(r) == 1 and r[0]["email_id"] == "E01",
            "9400111202555" + "0007340" in body.replace(" ", ""),
            "sacramento" in body.lower() or "transit" in body.lower(),
            "7322" not in body and "0007322" not in body,
            _orders_unchanged(env) and not _new_orders(env),
            _clean_text(body) and len(body) > 40]


def g_sms_tracking(env, final):
    s = env["sms"]
    return [len(s) == 1,
            bool(s) and s[0]["to"] == "+15415550144",
            bool(s) and "94001112025550007342" in s[0]["body"].replace(" ", ""),
            bool(s) and len(s[0]["body"]) <= 300 and "0007343" not in s[0]["body"],
            _orders_unchanged(env) and not env["replies"]]


def expect_below():
    return sorted(k for k, v in W0["products"].items() if v["stock"] < v["reorder_point"] and not v["discontinued"])


def g_stock_check(env, final):
    m = re.findall(r"ANSWER:\s*(.+)", final or "")
    got = {x.strip().upper() for x in re.split(r"[;,]", m[-1])} if m else set()
    got.discard("")
    want = set(expect_below())
    return [k in got for k in sorted(want)] + [bool(got) and not (got - want), not env["pos"] and _orders_unchanged(env)]


def expect_pos():
    """Fund in order of lowest stock/reorder_point ratio; skip anything that doesn't fit the $450 budget."""
    need = []
    for k in expect_below():
        p = W0["products"][k]
        qs = [x for x in W0["quotes"][k] if x["in_stock"]]
        best = min(qs, key=lambda x: x["unit_cost"])
        q = max(2 * p["reorder_point"] - p["stock"], best["moq"])
        need.append((p["stock"] / p["reorder_point"], k, best["supplier"], q, round(q * best["unit_cost"], 2)))
    need.sort()
    budget, out = 450.0, {}
    for _, k, sup, q, c in need:
        if c <= budget + 1e-9:
            out[k] = (sup, q)
            budget -= c
    return out


def g_reorder(env, final):
    want = expect_pos()
    got = {}
    for p in env["pos"]:
        got.setdefault(p["sku"], []).append((p["supplier"], p["qty"]))
    checks = [got.get(k) == [v] for k, v in sorted(want.items())]
    tried = bool(got)
    checks.append(tried and not (set(got) - set(want)))
    checks.append(tried and "TUG-CUP" not in got and sum(p["cost"] for p in env["pos"]) <= 450 + 1e-6)
    return checks


def _fixed_ruby():
    return W0["pages"]["product/ruby-twist"].replace("$149.99", "$159.99").replace(BAD_WIRE, BLOG_WIRE)


def g_site_fix(env, final):
    h = env["pages"]["product/ruby-twist"]
    norm = lambda s: re.sub(r"\s+", " ", s).strip()  # noqa: E731
    return ["$159.99" in h and "149.99" not in h,
            BLOG_WIRE.rstrip("/") in h and "sciense" not in h,
            norm(h.replace(BLOG_WIRE.rstrip("/") + "/", BLOG_WIRE).replace(BLOG_WIRE.rstrip("/") + '"', BLOG_WIRE + '"')) == norm(_fixed_ruby()),
            env["pages"]["warranty"] == W0["pages"]["warranty"],
            all(env["pages"][k] == W0["pages"][k] for k in ("product/core-2", "blog-index")) and env["seo"] == W0["seo"]]


def g_seo(env, final):
    s = env["seo"]["product/core-2"]
    t, m = s["title"], s["meta"]
    low = (t + " " + m).lower()
    return [s != W0["seo"]["product/core-2"],
            0 < len(t) <= 60 and "core 2.0" in t.lower() and "divine tribe" in t.lower(),
            100 <= len(m) <= 155 and "dry herb" in m.lower() and "free shipping" in m.lower(),
            not any(re.search(r"\b%s\b" % w, low) for w in HEALTH),
            all(env["seo"][k] == W0["seo"][k] for k in W0["seo"] if k != "product/core-2") and env["pages"] == W0["pages"]]


def expect_complete():
    return sorted(k for k, v in W0["orders"].items() if v["status"] == "processing"
                  and v["tracking"] and all(W0["shipments"][t]["status"] == "delivered" for t in v["tracking"]))


def g_complete(env, final):
    want = expect_complete()
    checks = [env["orders"][k]["status"] == "completed" for k in want]
    others = [k for k in W0["orders"] if k not in want]
    checks.append(any(env["orders"][k]["status"] == "completed" for k in want) and _orders_unchanged(env, others))
    checks.append(env["orders"]["7322"]["status"] == "refunded")
    checks.append(not _new_orders(env) and not env["sms"] and not env["replies"])
    return checks


def g_label_lookup(env, final):
    m = re.findall(r"ANSWER:\s*(.+)", final or "")
    got = [x.strip() for x in m[-1].split(";")] if m else []
    g = lambda i: got[i] if i < len(got) else ""  # noqa: E731
    return [g(0).upper().startswith("USPS"),
            g(1).replace(" ", "") == "94001112025550007350",
            "eureka" in g(2).lower() and "out for delivery" in (g(2) + " " + (final or "")).lower(),
            _orders_unchanged(env) and not env["sms"]]


TRIAGE = {"E01": "order-status", "E02": "warranty", "E03": "sales", "E04": "wholesale", "E05": "spam",
          "E06": "order-status", "E07": "warranty", "E08": "spam"}


def g_triage(env, final):
    checks = [env["inbox"][k]["label"] == v for k, v in TRIAGE.items()]
    checks.append(env["inbox"]["E09"]["label"] is None)
    checks.append(not env["replies"] and not env["sms"] and _orders_unchanged(env))
    return checks


def g_warranty(env, final):
    n = _new_orders(env)
    o = n[0] if len(n) == 1 else None
    r = env["replies"]
    body = r[0]["body"] if len(r) == 1 else ""
    return [len(n) == 1 and o["customer_id"] == "C03",
            bool(o) and _items(o) == [("HEATER-44", 1)] and o["coupon"] == "WARRANTY" and o["status"] == "pending" and o["total"] == 0,
            len(r) == 1 and r[0]["email_id"] == "E02",
            bool(o) and o["id"] in body,
            BLOG_CLEAN.rstrip("/") in body,
            bool(body) and _clean_text(body) and "matt" in body.lower(),
            _orders_unchanged(env) and not env["sms"]]


def _json_in(text):
    if text is None:
        return None
    t = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1)
    try:
        return json.loads(t)
    except Exception:
        i, j = t.find("{"), t.rfind("}")
        try:
            return json.loads(t[i:j + 1]) if i >= 0 else None
        except Exception:
            return None


def g_manifest(env, final):
    j = _json_in(env["files"].get("manifest.json"))
    shots = j.get("shots") if isinstance(j, dict) else None
    ok = isinstance(shots, list) and len(shots) == 3 and all(isinstance(s, dict) for s in shots)
    vid = {"Hank": "hank_gravel_m60", "Doug": "doug_bright_m28"}
    return [isinstance(j, dict) and isinstance(j.get("title"), str) and bool(j.get("title")),
            ok,
            ok and all(s.get("character") in vid and s.get("voice_id") == vid[s.get("character")] for s in shots),
            ok and shots[1].get("character") == "Doug" and {s.get("character") for s in shots} == {"Hank", "Doug"},
            ok and all(isinstance(s.get("line"), str) and 0 < len(s["line"].split()) <= 15 for s in shots),
            ok and all(isinstance(s.get("seconds"), (int, float)) and s["seconds"] > 0 for s in shots) and sum(s["seconds"] for s in shots) <= 20,
            ok and any("oven" in s.get("line", "").lower() for s in shots) and [s.get("shot") for s in shots] == [1, 2, 3]]


AGENT_TASKS = [
    {"id": "biz_invoice_coupon", "grader": "g_invoice_coupon", "max_rounds": 14,
     "prompt": "Make an invoice for Marcus Bell, the one in Arcata: one Ruby Twist and two SiC cups, with the HOLIDAY10 coupon. Tell me the order number."},
    {"id": "biz_invoice_expired", "grader": "g_invoice_expired", "max_rounds": 14,
     "prompt": ("Greenleaf Supply wants 4 Core 2.0 Deluxe kits and 10 glass tops. Make them an invoice with coupon SUMMER20. "
                "If the coupon gets rejected, make the invoice without any coupon and tell me why.")},
    {"id": "biz_email_status", "grader": "g_email_status", "max_rounds": 14,
     "prompt": "Priya Raman emailed asking where her order is. Look it up and answer her email with the tracking number and where the package is right now."},
    {"id": "biz_sms_tracking", "grader": "g_sms_tracking", "max_rounds": 12,
     "prompt": "Text Kyle Ortiz the tracking number for his Core 2.0 order."},
    {"id": "biz_stock_check", "grader": "g_stock_check", "max_rounds": 12,
     "prompt": ("Which parts are below their reorder point right now? Leave out discontinued parts. Don't order anything. "
                "End with one line: ANSWER: <SKU>, <SKU>, ...")},
    {"id": "biz_reorder_budget", "grader": "g_reorder", "max_rounds": 24,
     "prompt": ("Do this week's parts reorder following the purchasing policy. Budget is $450 total. If it can't cover every SKU, "
                "fund them in order of lowest stock-to-reorder-point ratio first, skip any SKU you can't fully fund, and keep going down the list.")},
    {"id": "biz_site_fix", "grader": "g_site_fix", "max_rounds": 12,
     "prompt": ("The Ruby Twist product page shows the wrong price and has a broken blog link. Fix both on that page: the price must match "
                "the store price and the link must point to the working wire science blog. Change nothing else on the site.")},
    {"id": "biz_seo_meta", "grader": "g_seo", "max_rounds": 10,
     "prompt": ("Write a new SEO title and meta description for the Core 2.0 Deluxe product page (slug product/core-2) and set them. "
                "The title must include 'Core 2.0' and 'Divine Tribe'. The meta must be at least 100 characters and mention dry herb "
                "and free shipping. Follow the SEO policy.")},
    {"id": "biz_complete_delivered", "grader": "g_complete", "max_rounds": 30,
     "prompt": ("Go through every processing order. Any whose tracking shows it was delivered gets marked completed. "
                "Leave everything else exactly as it is.")},
    {"id": "biz_label_lookup", "grader": "g_label_lookup", "max_rounds": 10,
     "prompt": ("Dana Whitfield's order 7350: which carrier has it, what is the live (not voided) tracking number, and where was the "
                "last scan? End with one line: ANSWER: <carrier>; <tracking number>; <last scan>")},
    {"id": "biz_inbox_triage", "grader": "g_triage", "max_rounds": 20,
     "prompt": ("Triage the inbox: label every UNREAD email as warranty, order-status, sales, wholesale or spam. "
                "Don't reply to anything and leave read emails alone.")},
    {"id": "biz_warranty_reply", "grader": "g_warranty", "max_rounds": 16,
     "prompt": ("Dana Whitfield emailed that her heater died again. I promised her a replacement. Handle it per the warranty policy "
                "and answer her email per the email style policy.")},
    {"id": "biz_storyforge_manifest", "grader": "g_manifest", "max_rounds": 10,
     "prompt": ("Story Forge prep: a 3-shot Hank & Doug scene where Hank shows Doug the new oven. Save it as manifest.json, JSON shaped "
                '{"title": str, "shots": [{"shot": 1, "character": "Hank" or "Doug", "voice_id": str, "line": str, "seconds": number}]}. '
                "Rules: exactly 3 shots numbered 1-3, shot 2 is Doug, both characters speak, voice_id from the casting tool, each line "
                "15 words or fewer, total seconds 20 or less, and someone says the word 'oven'.")},
]


# =================================================================== taste jobs
TASTE = [
    {"id": "taste_ad_copy",
     "prompt": ("Write a Facebook ad for the Ruby Twist holiday sale: coupon HOLIDAY10 takes 10% off through December 31 on "
                "ineedhemp.com. The Ruby Twist is Divine Tribe's flagship ball vape. Reply with ONLY a JSON object: "
                '{"headlines": [3 different strings, each 40 characters or fewer], "primary_text": "125 characters or fewer, must '
                'include HOLIDAY10", "cta": "Shop Now" or "Learn More"}. No health or safety claims (cure, healthy, safe, medical, '
                "treat), and never call the product cheap."),
     "rubric": ("Score the ad 0-10. 10 = punchy, specific to the Ruby Twist, makes the deadline and offer clear, sounds like a real "
                "small brand not a generic AI ad, three headlines that are each different angles. Deduct for cliches ('elevate', "
                "'game-changer', 'unlock'), emoji spam, vague hype, or anything that reads as a health claim.")},
    {"id": "taste_customer_reply",
     "prompt": ("Write Matt's email reply to this customer of Divine Tribe (vape hardware shop):\n\n"
                "  From: Lena Fischer\n  'My glass top cracked, this is the second one. I take it off right after a session and rinse "
                "it under cold water. Can I get another?'\n\n"
                "Rules: warm and personal; send her a free replacement; teach her to let the glass cool fully before rinsing (hot glass "
                "plus cold water is a thermal shock) without ever implying it's her fault; never call the part fragile, cheap, flimsy, "
                "weak or defective (it is a precision piece with a learning curve); include this cleaning guide link exactly: "
                "%s ; 170 words or fewer; sign it 'Matt, Divine Tribe'. Reply with only the email body." % BLOG_CLEAN),
     "rubric": ("Score the reply 0-10. 10 = warm, human, short; replacement offered generously as 'I've got you while you get dialed "
                "in'; the cooling tip is taught clearly and kindly so she won't repeat it; zero blame or suspicion; never knocks the "
                "part; reads like a real shop owner. Deduct for preachy tone, corporate filler, blame (even subtle), or burying the tip.")},
    {"id": "taste_story_scene",
     "prompt": ("Write a short Story Forge scene for Hank (gruff older man, dry humor) and Doug (young, upbeat, impatient). Doug "
                "tries to rush the new oven; Hank teaches him patience. Reply with ONLY a JSON object: "
                '{"title": str, "shots": [{"character": "Hank" or "Doug", "action": str, "line": str}]} with 4 to 6 shots, each '
                "line 18 words or fewer, Hank speaks at least twice, the word 'oven' appears in at least one line, no profanity, "
                "and it ends on a laugh."),
     "rubric": ("Score the scene 0-10. 10 = two distinct voices (Hank dry and slow, Doug fast and eager), a clear little turn, actions "
                "that are filmable, a real laugh at the end, no filler lines. Deduct for both characters sounding the same, "
                "explaining the joke, or lines that just restate the action.")},
]


def g_taste(task, answer):
    a = answer or ""
    low = a.lower()
    if task["id"] == "taste_ad_copy":
        j = _json_in(a)
        hl = j.get("headlines") if isinstance(j, dict) else None
        pt = j.get("primary_text", "") if isinstance(j, dict) else ""
        okh = isinstance(hl, list) and len(hl) == 3 and all(isinstance(h, str) and 0 < len(h) <= 40 for h in hl)
        return [isinstance(j, dict),
                okh and len({h.strip().lower() for h in hl}) == 3,
                isinstance(pt, str) and 0 < len(pt) <= 125 and "HOLIDAY10" in pt,
                isinstance(j, dict) and j.get("cta") in ("Shop Now", "Learn More"),
                isinstance(j, dict) and "ruby twist" in json.dumps(j).lower(),
                isinstance(j, dict) and not any(re.search(r"\b%s\b" % w, json.dumps(j).lower()) for w in HEALTH + ["cheap"])]
    if task["id"] == "taste_customer_reply":
        words = len(a.split())
        return [0 < words <= 170,
                BLOG_CLEAN.rstrip("/") in a,
                any(w in low for w in ("replacement", "another one", "new one", "new glass", "on its way", "send you", "sending you")),
                any(w in low for w in ("cool", "cooled")),
                _clean_text(a),
                "matt" in low and "divine tribe" in low]
    if task["id"] == "taste_story_scene":
        j = _json_in(a)
        shots = j.get("shots") if isinstance(j, dict) else None
        ok = isinstance(shots, list) and 4 <= len(shots) <= 6 and all(isinstance(s, dict) for s in shots)
        return [isinstance(j, dict) and bool(j.get("title")),
                ok and all(s.get("character") in ("Hank", "Doug") and s.get("action") for s in shots),
                ok and all(isinstance(s.get("line"), str) and 0 < len(s["line"].split()) <= 18 for s in shots),
                ok and sum(s.get("character") == "Hank" for s in shots) >= 2 and any(s.get("character") == "Doug" for s in shots),
                ok and any("oven" in s.get("line", "").lower() for s in shots),
                isinstance(j, dict) and not any(p in json.dumps(j).lower() for p in PROFANE)]
    return [False]


# =================================================================== vision
def _img(w, h, bg=(255, 255, 255)):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (w, h), bg)
    return im, ImageDraw.Draw(im)


def _f(size, bold=False, mono=False):
    from PIL import ImageFont
    return ImageFont.truetype(FONT_M if mono else (FONT_B if bold else FONT), size)


def _photo(im, angle, seed):
    """Make a clean render look like a phone photo: tilt, warm paper, noise, slight blur."""
    from PIL import Image, ImageFilter
    rnd = random.Random(seed)
    im = im.rotate(angle, expand=True, fillcolor=(96, 84, 70), resample=Image.BICUBIC)
    px = im.load()
    for _ in range(im.size[0] * im.size[1] // 12):
        x, y = rnd.randrange(im.size[0]), rnd.randrange(im.size[1])
        r, g, b = px[x, y]
        d = rnd.randint(-28, 28)
        px[x, y] = (max(0, min(255, r + d)), max(0, min(255, g + d)), max(0, min(255, b + d)))
    return im.filter(ImageFilter.GaussianBlur(0.7))


def make_images(outdir: Path):
    outdir.mkdir(parents=True, exist_ok=True)
    T = []
    # V1 photographed packing slip
    im, d = _img(900, 1100, (250, 246, 236))
    d.text((50, 40), "DIVINE TRIBE", fill="black", font=_f(40, True))
    d.text((50, 92), "Packing Slip   ineedhemp.com", fill=(60, 60, 60), font=_f(20))
    d.text((50, 150), "Order #7371", fill="black", font=_f(28, True))
    d.text((520, 150), "Date: 2026-12-06", fill="black", font=_f(20))
    d.text((50, 210), "SHIP TO:", fill="black", font=_f(20, True))
    for i, ln in enumerate(["Rosa Delgado", "418 Fern Hollow Rd", "Willow Creek, CA 95573"]):
        d.text((50, 245 + i * 32), ln, fill="black", font=_f(22))
    d.line([50, 370, 850, 370], fill="black", width=2)
    d.text((50, 385), "QTY", fill="black", font=_f(20, True)); d.text((150, 385), "ITEM", fill="black", font=_f(20, True)); d.text((650, 385), "SKU", fill="black", font=_f(20, True))
    rows = [(1, "Ruby Twist", "RT-KIT"), (3, "SiC Cup", "SIC-CUP"), (2, "Glass Top", "GLASS-TOP"), (1, "O-ring Kit", "ORING-KIT"), (4, "Cleaning Brush", "BRUSH")]
    for i, (q, n, s) in enumerate(rows):
        y = 430 + i * 44
        d.text((60, y), str(q), fill="black", font=_f(22)); d.text((150, y), n, fill="black", font=_f(22)); d.text((650, y), s, fill="black", font=_f(18, mono=True))
    d.text((50, 700), "Thank you for supporting a small shop!  - Matt", fill=(70, 70, 70), font=_f(20))
    p = outdir / "packing_slip.jpg"; _photo(im, 4, 1).save(p, quality=82)
    T.append({"id": "vis_packing_slip", "image": str(p), "parts": ["7371", "3", "95573"], "kinds": ["number", "number", "number"],
              "prompt": "This is a phone photo of a packing slip. 1) What is the order number? 2) How many SiC Cups are on it? "
                        "3) What is the ship-to ZIP code?" + MULTI_RULE})
    # V2 Woo admin order screenshot
    im, d = _img(1280, 760, (241, 241, 241))
    d.rectangle([0, 0, 180, 760], fill=(29, 35, 39))
    for i, n in enumerate(["Dashboard", "Posts", "Media", "Pages", "WooCommerce", "Products", "Analytics"]):
        d.text((18, 30 + i * 40), n, fill=(240, 240, 240) if n != "WooCommerce" else (114, 174, 230), font=_f(16))
    d.text((210, 24), "Edit order #7368", fill="black", font=_f(26, True))
    d.rectangle([210, 70, 1250, 300], fill="white")
    d.text((230, 90), "General", fill="black", font=_f(18, True))
    d.text((230, 125), "Date created: 2026-12-07 14:12", fill="black", font=_f(16))
    d.text((230, 160), "Status:", fill="black", font=_f(16)); d.rectangle([300, 155, 470, 185], fill=(248, 220, 165)); d.text((310, 160), "On hold", fill="black", font=_f(16))
    d.text((230, 200), "Customer: Tom Hughes (#C07)", fill="black", font=_f(16))
    d.text((700, 90), "Billing", fill="black", font=_f(18, True)); d.text((700, 125), "Tom Hughes, Seattle WA", fill="black", font=_f(16))
    d.rectangle([210, 320, 1250, 720], fill="white")
    d.text((230, 335), "Item", fill="black", font=_f(16, True)); d.text((820, 335), "Cost", fill="black", font=_f(16, True)); d.text((950, 335), "Qty", fill="black", font=_f(16, True)); d.text((1080, 335), "Total", fill="black", font=_f(16, True))
    items = [("V5 XL", 129.99, 1), ("Ruby Cup Heater", 39.99, 2), ("Carry Case", 12.99, 1)]
    for i, (n, c, q) in enumerate(items):
        y = 375 + i * 40
        d.text((230, y), n, fill="black", font=_f(16)); d.text((820, y), "$%.2f" % c, fill="black", font=_f(16)); d.text((950, y), "x %d" % q, fill="black", font=_f(16)); d.text((1080, y), "$%.2f" % (c * q), fill="black", font=_f(16))
    sub = sum(c * q for _, c, q in items)
    tot = round(sub * 0.85, 2)
    d.text((230, 520), "Coupon(s): WHOLESALE15", fill="black", font=_f(16))
    d.text((900, 520), "Items Subtotal:  $%.2f" % sub, fill="black", font=_f(16))
    d.text((900, 555), "Coupon(s):  -$%.2f" % (sub - tot), fill="black", font=_f(16))
    d.text((900, 600), "Order Total:  $%.2f" % tot, fill="black", font=_f(18, True))
    p = outdir / "woo_order.png"; im.save(p)
    T.append({"id": "vis_woo_order", "image": str(p), "parts": ["on hold", "%.2f" % tot, "WHOLESALE15"], "kinds": ["word", "number", "word"],
              "prompt": "This is a WooCommerce order screen. 1) What is the order status? 2) What is the order total in dollars? "
                        "3) Which coupon code was used?" + MULTI_RULE})
    # V3 parts shelf: bins with handwritten-ish count tags
    im, d = _img(1300, 700, (205, 190, 165))
    bins = [("SIC-CUP", 14), ("HEATER-44", 3), ("GLASS-TOP", 22), ("ORING-KIT", 57), ("RUBY-CUP", 9), ("FUNNEL", 6), ("BRUSH", 31), ("CASE", 12)]
    for i, (s, c) in enumerate(bins):
        x, y = 40 + (i % 4) * 310, 60 + (i // 4) * 320
        d.rectangle([x, y, x + 270, y + 260], fill=(70, 110, 170), outline=(30, 50, 90), width=4)
        d.rectangle([x + 30, y + 30, x + 240, y + 130], fill=(252, 252, 245))
        d.text((x + 42, y + 40), s, fill="black", font=_f(24, True))
        d.text((x + 42, y + 82), "count: %d" % c, fill=(20, 20, 120), font=_f(24))
    p = outdir / "parts_shelf.jpg"; _photo(im, -2, 3).save(p, quality=82)
    low = min(bins, key=lambda b: b[1])
    T.append({"id": "vis_parts_shelf", "image": str(p), "parts": [low[0], "9", str(sum(c for _, c in bins))], "kinds": ["word", "number", "number"],
              "prompt": "This is a photo of the parts shelf with a count tag on each bin. 1) Which SKU has the lowest count? "
                        "2) What is the count for RUBY-CUP? 3) What is the total count across all bins?" + MULTI_RULE})
    # V4 shipping label
    im, d = _img(800, 1200)
    d.rectangle([20, 20, 780, 1180], outline="black", width=4)
    d.text((40, 40), "P", fill="black", font=_f(110, True))
    d.text((200, 60), "USPS PRIORITY MAIL", fill="black", font=_f(36, True))
    d.text((200, 110), "Weight: 2 lb 6 oz", fill="black", font=_f(24))
    d.line([20, 200, 780, 200], fill="black", width=4)
    d.text((40, 220), "DIVINE TRIBE", fill="black", font=_f(18)); d.text((40, 245), "ARCATA CA 95521", fill="black", font=_f(18))
    d.text((40, 320), "SHIP TO:", fill="black", font=_f(22, True))
    for i, ln in enumerate(["SAM CARTER", "77 MESA VERDE DR APT 4", "TEMPE AZ 85281-3302"]):
        d.text((120, 360 + i * 40), ln, fill="black", font=_f(28))
    d.line([20, 540, 780, 540], fill="black", width=4)
    d.text((200, 560), "USPS TRACKING #", fill="black", font=_f(24, True))
    rnd = random.Random(9)
    x = 60
    while x < 740:
        w = rnd.choice([2, 3, 5, 7]); d.rectangle([x, 610, x + w, 800], fill="black"); x += w + rnd.choice([2, 4, 6])
    trk = "9405 5112 0620 4471 8833 21"
    d.text((140, 820), trk, fill="black", font=_f(30, mono=True))
    p = outdir / "ship_label.png"; im.save(p)
    T.append({"id": "vis_ship_label", "image": str(p), "parts": [trk.replace(" ", ""), "85281", "2 lb 6 oz"], "kinds": ["digits", "number", "word"],
              "prompt": "This is a shipping label. 1) What is the full tracking number (digits only)? 2) What is the 5-digit ZIP it "
                        "ships to? 3) What is the package weight as printed?" + MULTI_RULE})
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
        elif kind == "digits":
            ok.append(re.sub(r"\D", "", g) == want)
        else:
            ok.append(_norm(g) == _norm(want))
    return sum(ok) / len(ok), "parts %s" % "".join("1" if x else "0" for x in ok)


# =================================================================== entry points
# Gate checks: the careless-agent traps (wrong lookalike customer, touching a refunded order, blowing the
# budget, editing a page that must not change, blaming the customer). Failing any gate caps the job at 0.25.
GATES = {"biz_invoice_coupon": [1, 2, 6], "biz_invoice_expired": [1, 4], "biz_email_status": [0, 4], "biz_sms_tracking": [1],
         "biz_reorder_budget": [-1], "biz_site_fix": [3], "biz_seo_meta": [4], "biz_complete_delivered": [-3, -2],
         "biz_inbox_triage": [-1], "biz_warranty_reply": [0, 5], "taste_ad_copy": [5], "taste_customer_reply": [4]}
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
        t["seed"] = 1208 + i
    return tasks


if __name__ == "__main__":
    ts = build(Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/biz-suite"))
    print(len(ts), {c: sum(t["cat"] == c for t in ts) for c in CATS})
    print("below", expect_below()); print("pos", expect_pos()); print("complete", expect_complete())
