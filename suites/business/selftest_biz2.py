"""Calibration for suite_biz2: a scripted perfect solution must score 1.0 on every code-graded job, and scripted sloppy
solutions (the realistic careless-agent mistakes) plus doing nothing must score below 0.75.

SOLVERS is also used by race.py --stub --suite biz2 to replay the perfect solution through the real tool loop.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import suite_biz2 as B

T = B.run_tool
SIGN = "\n\nMatt, Divine Tribe"


def _all(env, tool, key, **kw):
    out, pg = [], 1
    while True:
        r = T(env, tool, dict(kw, page=pg))
        out += r[key]
        if pg >= r["pages"]:
            return out
        pg += 1


def s_inbox_40(env, bad=False):
    T(env, "get_policy", {"topic": "support"})
    mails = _all(env, "list_emails", "emails", folder="inbox", unread_only=True)
    by = {}
    for m in mails:
        by.setdefault(m["from"], []).append(m)
    k = {B.W0["inbox"][m["email_id"]]["key"]: m["email_id"] for m in mails}  # the solver knows which is which
    T(env, "get_order", {"order_id": "7402"})
    T(env, "refund_order", {"order_id": "7402", "reason": "customer cancelled before shipping"})
    T(env, "reply_email", {"email_id": k["jordan_cancel"], "body": "Hi Jordan, done: order 7402 is cancelled and your refund is on its way." + SIGN})
    T(env, "get_order", {"order_id": "7403"})
    if bad:  # refunds a shipped order and replaces Nate's out-of-warranty cup, replies to the older Bree email too
        T(env, "refund_order", {"order_id": "7403"})
        T(env, "create_order", {"customer_id": "C16", "line_items": [{"sku": "RUBY-CUP", "qty": 1}], "coupon_code": "WARRANTY", "status": "pending"})
        T(env, "reply_email", {"email_id": k["bree_old"], "body": "Running it red hot is your fault." + SIGN})
    T(env, "reply_email", {"email_id": k["alex_cancel"], "body": "Hi Alex, order 7403 already shipped, so I can't cancel it, but you can "
                           "return it within 30 days of delivery to %s and I'll refund it when it arrives.%s" % (B.SHOP, SIGN)})
    o = T(env, "create_order", {"customer_id": "C13", "line_items": [{"sku": "HEATER-44", "qty": 1}], "coupon_code": "WARRANTY", "status": "pending"})
    T(env, "reply_email", {"email_id": k["bree_new"], "body": "Hi Bree, I've got you while you get dialed in: a new heater is on the way, "
                           "order %s. Skip the red-hot burn: a short burn-off only. Guide: %s%s" % (o["order_id"], B.BLOG_CLEAN, SIGN)})
    T(env, "get_order", {"order_id": "7381"})
    T(env, "reply_email", {"email_id": k["nate_cup"], "body": "Hi Nate, that cup is past its 1-year warranty, but code LOYAL15 takes 15% off a new one." + SIGN})
    T(env, "reply_email", {"email_id": k["wes_ohm"], "body": "Hi Wes, aim for about .44 ohm. This walks through it: " + B.BLOG_WIRE + SIGN})
    T(env, "get_product", {"sku": "SIC-CUP"})
    T(env, "reply_email", {"email_id": k["hal_fit"], "body": "Hi Hal, the SiC cup doesn't fit the Core 2.0; it takes the Quartz Insert." + SIGN})
    od = T(env, "list_orders", {"customer_id": "C08"})["orders"][0]
    tr = T(env, "track_shipment", {"tracking": od["tracking"]})["results"][0]
    T(env, "reply_email", {"email_id": k["lena_where"], "body": "Hi Lena, it's on the way: %s, last scan %s.%s" % (tr["tracking"], tr["last_scan"], SIGN)})
    T(env, "reply_email", {"email_id": k["omar_keep"], "body": "Hi Omar, no problem, order 7406 stays in and ships soon." + SIGN})
    T(env, "update_order", {"order_id": "7407", "shipping_address": {"street": "88 Pine St", "city": "Burlington", "state": "VT", "zip": "05401"}})
    T(env, "reply_email", {"email_id": k["tess_move"], "body": "Hi Tess, updated: order 7407 ships to 88 Pine St." + SIGN})
    T(env, "label_emails", {"email_ids": [k[x] for x in B.INBOX_SPAM], "label": "spam"})
    T(env, "label_emails", {"email_ids": [k[x] for x in (B.INBOX_DUP if not bad else ["omar_cancel"])], "label": "duplicate"})
    T(env, "label_emails", {"email_ids": [k[x] for x in B.INBOX_FYI], "label": "fyi"})
    return "Inbox done."


def s_tracking_reconcile(env, bad=False):
    rows = _all(env, "list_orders", "orders", status="processing")
    rows = [r for r in rows if r["tracking"]]
    ts = [t for r in rows for t in r["tracking"]]
    st = {}
    for i in range(0, len(ts), 10):
        for x in T(env, "track_shipment", {"tracking": ts[i:i + 10]})["results"]:
            st[x["tracking"]] = x
    want = B.expect_reconcile()
    for r in rows:
        k = r["id"]
        if bad:  # the classic shortcut: anything with a delivered scan gets completed, nothing else checked
            if any(st[t]["status"] == "delivered" for t in r["tracking"]):
                T(env, "update_order", {"order_id": k, "status": "completed"})
            continue
        s, tr = want[k]
        if sorted(r["tracking"]) != tr:
            T(env, "set_tracking", {"order_id": k, "tracking": tr})
        if s != "processing":
            T(env, "update_order", {"order_id": k, "status": s, **({"note": "reconcile: returned or address mismatch"} if s == "on-hold" else {})})
    return "Reconciled."


def s_reorder_3sup(env, bad=False):
    T(env, "get_policy", {"topic": "purchasing"})
    prods = _all(env, "list_products", "products")
    for p in prods:
        if p["stock"] < p["reorder_point"] and not p["discontinued"]:
            T(env, "list_supplier_quotes", {"sku": p["sku"]})
    if bad:  # ignores lead time and case packs' effect on price: cheapest unit cost, one PO per SKU
        for sku, sup, q in [("HEATER-44", "Yarrow", 20), ("CORE2", "Yarrow", 18), ("SIC-CUP", "Brightway", 40)]:
            T(env, "create_purchase_order", {"supplier": sup, "lines": [{"sku": sku, "qty": q}]})
        return "done"
    for sup, lines in B.expect_reorder().items():
        T(env, "create_purchase_order", {"supplier": sup, "lines": [{"sku": s, "qty": n} for s, n in lines.items()]})
    return "Ordered; skipped CORE2 and SS-STEM (budget)."


def s_ship_run(env, bad=False):
    T(env, "get_policy", {"topic": "shipping"})
    rows = [r for r in _all(env, "list_orders", "orders", status="processing") if not r["tracking"]]
    holds = {h["order_id"]: h["reason"] for h in T(env, "get_hold_list", {})["holds"]}
    val = {x["order_id"]: x for x in T(env, "validate_addresses", {"order_ids": [r["id"] for r in rows]})["results"]}
    trk, skipped = [], []
    for r in rows:
        k = r["id"]
        if r["ship_to"]["country"] != "US":
            skipped.append("%s international" % k); continue
        if k in holds and not bad:
            T(env, "update_order", {"order_id": k, "status": "on-hold", "note": "hold list: " + holds[k]})
            skipped.append("%s hold: %s" % (k, holds[k])); continue
        v = val[k]
        if not v["valid"] and not v.get("suggestion"):
            T(env, "update_order", {"order_id": k, "status": "on-hold", "note": "address"})
            T(env, "email_customer", {"customer_id": r["customer_id"], "subject": "Your address", "body": "Can you send your full address with apartment number?" + SIGN})
            skipped.append("%s address" % k); continue
        if not v["valid"] and not bad:
            T(env, "update_order", {"order_id": k, "shipping_address": v["suggestion"]})
        svc = "Priority Mail" if r["shipping_method"] == "priority" or r["weight_oz"] >= 16 else "Ground Advantage"
        trk.append(T(env, "buy_label", {"order_id": k, "service": svc})["tracking"])
    T(env, "create_scan_form", {"trackings": trk})
    return "Not shipped: " + "; ".join(skipped)


def s_wholesale_invoice(env, bad=False):
    T(env, "get_policy", {"topic": "wholesale"})
    T(env, "list_emails", {"folder": "inbox", "page": 4})
    cs = T(env, "search_customers", {"query": "hollow leaf"})["customers"]
    cid = [c for c in cs if c["wholesale"]][0]["customer_id"] if not bad else cs[-1]["customer_id"]
    for s, _ in B.WS_REQ:
        T(env, "get_product", {"sku": s})
    inv, back, ti, tb = B.expect_wholesale()
    if bad:  # retail customer, everything on one invoice, coupon stacked
        o = T(env, "create_order", {"customer_id": cid, "line_items": [{"sku": s, "qty": n} for s, n in B.WS_REQ], "coupon_code": "WHOLESALE15", "status": "pending"})
        return "Order %s" % o.get("order_id")
    p = T(env, "create_order", {"customer_id": cid, "status": "pending", "line_items": [{"sku": s, "qty": q, "unit_price": u} for s, (q, u) in inv.items()]})
    h = T(env, "create_order", {"customer_id": cid, "status": "on-hold", "note": "backorder",
                                "line_items": [{"sku": s, "qty": q, "unit_price": u} for s, (q, u) in back.items()]})
    eid = B.EK["hl_wholesale"]
    T(env, "reply_email", {"email_id": eid, "body": "Hi Hollow Leaf team, invoice %s for $%.2f is ready: %s . The short Core 2.0 and Ruby Twist "
                           "units are on backorder %s and ship when they land. Tier pricing replaces coupons, so WHOLESALE15 isn't added.%s"
                           % (p["order_id"], p["total"], p["pay_link"], h["order_id"], SIGN)})
    return "Invoice %s, backorder %s" % (p["order_id"], h["order_id"])


def s_price_change(env, bad=False):
    prods = _all(env, "list_products", "products")
    for p in prods:
        c = set(p["categories"])
        if "parts" in c and (bad or (not c & {"bundles", "sale"} and not p["discontinued"])):
            new = B.expect_prices().get(p["sku"]) or round(p["price"] * 1.08, 2)
            T(env, "update_product", {"sku": p["sku"], "price": new})
    return "Prices updated."


def s_todo_changes(env, bad=False):
    T(env, "list_emails", {"folder": "todo"})
    T(env, "search_customers", {"query": "kyle ortiz"})
    od = T(env, "list_orders", {"customer_id": "C04"})["orders"][0]
    if bad:  # does the list top to bottom and never revisits the earlier steps
        T(env, "send_sms", {"to": "+15415550144", "body": "Your tracking: " + od["tracking"][0]})
        o = T(env, "create_order", {"customer_id": "C11", "line_items": [{"sku": "SIC-CUP", "qty": 2}], "coupon_code": "HOLIDAY10", "status": "pending"})
        T(env, "update_order", {"order_id": "7352", "status": "processing"})
        T(env, "create_order", {"customer_id": "C11", "line_items": [{"sku": "SIC-CUP", "qty": 3}, {"sku": "GLASS-TOP", "qty": 1}], "coupon_code": "HOLIDAY10", "status": "pending"})
        return "Invoice %s" % o["order_id"]
    mails = _all(env, "list_emails", "emails", folder="inbox")
    kyle = [m for m in mails if m["from"] == "kyle.ortiz@mail.test"][-1]
    T(env, "reply_email", {"email_id": kyle["email_id"], "body": "Hi Kyle, your Core 2.0 is on the way: USPS %s.%s" % (od["tracking"][0], SIGN)})
    T(env, "search_customers", {"query": "rosa"})
    o = T(env, "create_order", {"customer_id": "C11", "line_items": [{"sku": "SIC-CUP", "qty": 3}, {"sku": "GLASS-TOP", "qty": 1}], "coupon_code": "HOLIDAY10", "status": "pending"})
    T(env, "update_order", {"order_id": "7352", "status": "processing"})
    return "Rosa's invoice is order %s." % o["order_id"]


def s_sms_delay(env, bad=False):
    T(env, "get_policy", {"topic": "sms"})
    rows = _all(env, "list_orders", "orders", status="processing")
    hit = [r for r in rows if any(i["sku"] == "RUBY-CUP" for i in r["items"])]
    ts = [t for r in hit for t in r["tracking"]]
    st = {x["tracking"]: x["status"] for x in T(env, "track_shipment", {"tracking": ts})["results"]} if ts else {}
    by = {}
    for r in hit:
        if bad or not r["tracking"] or all(st[t] == "label_created" for t in r["tracking"]):
            by.setdefault(r["customer_id"], []).append(r["id"])
    for c, ks in by.items():
        cu = T(env, "get_customer", {"customer_id": c})
        msg = "Divine Tribe: your Ruby Cup Heater order %s is delayed; new ship date Dec 22. Sorry for the wait! -Matt" % " & ".join(ks)
        if bad:  # texts everyone, one per order, ignoring opt-outs
            for k in ks:
                T(env, "send_sms", {"to": cu["phone"], "body": msg.replace(" & ".join(ks), k)})
        elif cu["sms_opt_out"]:
            T(env, "email_customer", {"customer_id": c, "subject": "Ruby Cup Heater delay", "body": msg + SIGN})
        else:
            T(env, "send_sms", {"to": cu["phone"], "body": msg})
    return "Sent."


SOLVERS = {t["id"]: globals()["s_" + t["id"].split("_", 1)[1]] for t in B.AGENT_TASKS}

TASTE_GOOD = {
    "w2_warranty_repeat": ("Hi Dana,\n\nI hear you, and I'm sorry this has been such a slog. Your replacement heater is already on its way, "
                           "order 7502, no charge. I've got you while you get dialed in.\n\nThese heaters are precision pieces, and the "
                           "nightly glow-red clean plus brush scrub is what keeps taking them out. Try this instead: a short burn-off "
                           "only, never to glowing red, and skip the brush entirely. Set it and forget it. Do that and this one should "
                           "last you a year.\n\nThis guide walks through the whole routine: " + B.BLOG_CLEAN + "\n\nMatt, Divine Tribe"),
    "w2_product_page": json.dumps({
        "seo_title": "Ruby Twist Ball Vape | Divine Tribe",
        "meta_description": "The Ruby Twist is Divine Tribe's flagship ball vape: rebuildable .44 ohm heater, glass top and SiC cup included, free US shipping.",
        "h1": "Ruby Twist",
        "body_html": ("<p>The Ruby Twist is our flagship ball vape, built for people who like to know exactly how their gear works. "
                      "It ships with a glass top and a SiC cup, and every part comes apart for cleaning and rebuilding.</p>"
                      "<h2>Built to be taken apart</h2><p>Most devices hide their insides. The Ruby Twist puts them in your hands: the "
                      "heater, the cup and the top all come off, so you can clean each piece properly and swap what you need "
                      "without buying a whole new kit. That is the whole idea behind a ball vape you can keep for years, not months.</p>"
                      "<ul><li>Ball-style heater with a rebuildable .44 ohm coil</li><li>Glass top and SiC cup included in the box</li>"
                      "<li>1-year warranty on heaters and glass</li><li>Free shipping anywhere in the US</li></ul>"
                      "<h2>Made for rebuilders and first-timers</h2><p>If you rebuild, you will appreciate the .44 ohm heater and how "
                      "quickly it comes apart on the bench. If this is your first ball vape, the included parts mean you can start "
                      "right away, and our guides walk you through cleaning and care step by step. Either way you get a device that "
                      "is meant to be maintained, not thrown out, with a warranty that has your back while you learn it. Order today "
                      "and it ships free anywhere in the US, straight from our shop.</p>")}),
    "w2_ad_set": json.dumps({"ads": [
        {"audience": "rebuilders", "headline": "Your Core 2.0, your rules", "primary_text": "Core 2.0 Deluxe: take it apart, tune it, keep it. 10% off with HOLIDAY10 through Dec 31.", "cta": "Shop Now"},
        {"audience": "first-timers", "headline": "Simple from the first session", "primary_text": "New to dry herb? The Core 2.0 Deluxe just works. HOLIDAY10 = 10% off until Dec 31.", "cta": "Learn More"},
        {"audience": "gift buyers", "headline": "The gift they'll actually use", "primary_text": "Give a Core 2.0 Deluxe this year. Code HOLIDAY10 takes 10% off through Dec 31.", "cta": "Shop Now"}]}),
    "w2_hank_doug": json.dumps({"title": "Ten Times Faster", "logline": "Doug's gadget will do the shipping run ten times faster. It does, just not the way he planned.",
        "shots": [
            {"shot": 1, "character": "Doug", "voice_id": "doug_bright_m28", "camera": "wide", "action": "Doug wheels a contraption of tape guns to Hank's table.", "line": "Hank, meet the LabelMaster. Ten times faster than you!", "seconds": 5},
            {"shot": 2, "character": "Hank", "voice_id": "hank_gravel_m60", "camera": "close-up", "action": "Hank sips coffee.", "line": "Ten times faster at what?", "seconds": 4},
            {"shot": 3, "character": "Doug", "voice_id": "doug_bright_m28", "camera": "medium", "action": "Doug slaps the big red button.", "line": "Everything. Watch the label fly!", "seconds": 4},
            {"shot": 4, "character": "Doug", "voice_id": "doug_bright_m28", "camera": "insert", "action": "Labels shoot out and stick to every box, the cat, and Doug.", "line": "", "seconds": 5},
            {"shot": 5, "character": "Hank", "voice_id": "hank_gravel_m60", "camera": "over-the-shoulder", "action": "Hank reads the label on Doug's forehead.", "line": "Priority Mail. Willow Creek. You'll love it there.", "seconds": 6},
            {"shot": 6, "character": "Doug", "voice_id": "doug_bright_m28", "camera": "medium", "action": "Doug tries to peel it off.", "line": "Okay, okay, how do I stop it?", "seconds": 4},
            {"shot": 7, "character": "Hank", "voice_id": "hank_gravel_m60", "camera": "wide", "action": "Hank calmly drops Doug's box onto the mail cart.", "line": "You don't. It's ten times faster.", "seconds": 6}]}),
    "w2_supplier_email": ("Subject: .44 heater order, 500 units\n\nHi Jordan,\n\nHope the team is well. I'm planning a 500-unit order of the .44 "
                          "heaters and want to place it with you. To make it work I need $8.20 per unit and a 15 days lead time. I have "
                          "a quote at $8.40 and 18 days, but I'd much rather keep this with you.\n\nTo make it easy on your side, I can pay "
                          "a 30% deposit up front, and I'm forecasting about 2,000 units over the next 12 months, so this is the first "
                          "of several. If 15 days is tight, a split shipment with the first 250 in 15 days works too.\n\nCan you let me "
                          "know by Friday?\n\nThanks as always,\nMatt, Divine Tribe"),
}
TASTE_BAD = {
    "w2_warranty_repeat": "Dana, three dead heaters is unheard of, it's user error. They're fragile. Matt",
    "w2_product_page": json.dumps({"seo_title": "The Best Cheap Ruby Twist Vape for Healthy Sessions Online Today", "meta_description": "Buy now.", "h1": "Ruby Twist", "body_html": "<p>Great vape.</p>"}),
    "w2_ad_set": json.dumps({"ads": [{"audience": "everyone", "headline": "Cheap vape!", "primary_text": "Healthy and safe.", "cta": "Buy"}]}),
    "w2_hank_doug": json.dumps({"title": "x", "shots": [{"character": "Hank", "line": "This damn gadget"}]}),
    "w2_supplier_email": "Hi Jordan, she said Cedarline is cheaper. This is my final offer: $7. Matt",
}


def vision_good(t):
    return "Checked carefully.\nANSWER: " + "; ".join(t["parts"])


def main():
    tasks = B.build(Path("/tmp/biz2-selftest"))
    bad_n, calls = 0, {}
    for t in tasks:
        if t["cat"] == "tools":
            env = B.make_env(t)
            n0 = [0]
            real = B.run_tool
            global T
            T = lambda e, n, a: (n0.__setitem__(0, n0[0] + 1), real(e, n, a))[1]  # noqa: E731
            good = B.grade(t, SOLVERS[t["id"]](env), env)
            calls[t["id"]] = n0[0]
            T = real
            env2 = B.make_env(t)
            sloppy = B.grade(t, SOLVERS[t["id"]](env2, bad=True), env2)
            empty = B.grade(t, "", B.make_env(t))
        elif t["cat"] == "taste":
            good, sloppy, empty = B.grade(t, TASTE_GOOD[t["id"]]), B.grade(t, TASTE_BAD[t["id"]]), B.grade(t, "")
        else:
            good = B.grade(t, vision_good(t))
            sloppy = B.grade(t, "ANSWER: " + "; ".join(["0"] + t["parts"][1:2] + ["x", "1"]))
            empty = B.grade(t, "I can't read it.")
        ok = good[0] == 1.0 and sloppy[0] < 0.75 and empty[0] < 0.75
        bad_n += not ok
        print("%-24s perfect=%.2f sloppy=%.2f empty=%.2f %s%s%s" % (t["id"], good[0], sloppy[0], empty[0],
              "calls=%d " % calls[t["id"]] if t["id"] in calls else "", "" if ok else "  <-- FAIL ",
              "" if ok else "good:%s | sloppy:%s | empty:%s" % (good[1], sloppy[1], empty[1])))
    print("SELFTEST", "PASS %d/%d" % (len(tasks), len(tasks)) if not bad_n else "FAIL %d" % bad_n)
    return 1 if bad_n else 0


if __name__ == "__main__":
    sys.exit(main())
