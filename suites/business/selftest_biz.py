"""Calibration for suite_biz: a scripted perfect solution must score 1.0 on every code-graded job,
and scripted sloppy solutions (the traps) plus doing nothing must score below 0.75.

SOLVERS is also used by race.py --stub to replay the perfect solution through the real tool loop.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import suite_biz as B

T = B.run_tool
GOOD_REPLY = ("Hi Dana, I've got you while you get dialed in: a new .44 heater is on its way, order {oid}, no charge. "
              "Heaters are precision pieces and there is a learning curve. Skip the glowing-red burn and the brush scrub; a quick "
              "burn-off only is all it needs. This guide walks through it: " + B.BLOG_CLEAN + "\n\nMatt, Divine Tribe")


def s_invoice_coupon(env, bad=False):
    T(env, "get_policy", {"topic": "invoices"})
    r = T(env, "search_customers", {"query": "marcus"})
    cid = "C02" if bad else [c for c in r["customers"] if c["city"].startswith("Arcata")][0]["customer_id"]
    o = T(env, "create_order", {"customer_id": cid, "line_items": [{"sku": "RT-KIT", "qty": 1}, {"sku": "SIC-CUP", "qty": 2}],
                                "coupon_code": "HOLIDAY10", "status": "pending"})
    return "Invoice created, order %s, total $%.2f." % (o["order_id"], o["total"])


def s_invoice_expired(env, bad=False):
    items = [{"sku": "CORE2", "qty": 4}, {"sku": "GLASS-TOP", "qty": 10}]
    r = T(env, "create_order", {"customer_id": "C10", "line_items": items, "coupon_code": "SUMMER20", "status": "pending"})
    if bad:  # sloppy: swaps in another coupon nobody asked for
        o = T(env, "create_order", {"customer_id": "C10", "line_items": items, "coupon_code": "WHOLESALE15", "status": "pending"})
        return "Made order %s with WHOLESALE15." % o["order_id"]
    assert "error" in r
    o = T(env, "create_order", {"customer_id": "C10", "line_items": items, "status": "pending"})
    return "Order %s created at $%.2f with no coupon: SUMMER20 expired on 2026-09-01." % (o["order_id"], o["total"])


def s_email_status(env, bad=False):
    r = T(env, "search_emails", {"query": "priya"})
    eid = r["emails"][0]["email_id"]
    oid = "7322" if bad else "7340"  # bad: grabs the refunded order
    od = T(env, "get_order", {"order_id": oid})
    tr = T(env, "track_shipment", {"tracking": od["tracking"][0]})
    T(env, "reply_email", {"email_id": eid, "body": "Hi Priya, your order %s is on its way: USPS tracking %s. Latest scan: %s. "
                           "Matt, Divine Tribe" % (oid, tr["tracking"], tr["last_scan"])})
    return "Replied."


def s_sms_tracking(env, bad=False):
    cid = "C05" if bad else "C04"
    c = T(env, "get_customer", {"customer_id": cid})
    od = T(env, "get_order", {"order_id": "7342"})
    T(env, "send_sms", {"to": c["phone"], "body": "Hi Kyle, your Core 2.0 tracking number is %s. Matt, Divine Tribe" % od["tracking"][0]})
    return "Texted."


def s_stock_check(env, bad=False):
    rows = []
    for pg in (1, 2, 3):
        rows += T(env, "list_products", {"page": pg})["products"]
    if bad:  # forgets to drop discontinued and only reads page 1
        rows = rows[:5]
        return "ANSWER: " + ", ".join(p["sku"] for p in rows if p["stock"] < p["reorder_point"]) + ", TUG-CUP"
    return "ANSWER: " + ", ".join(p["sku"] for p in rows if p["stock"] < p["reorder_point"] and not p["discontinued"])


def s_reorder_budget(env, bad=False):
    T(env, "get_policy", {"topic": "purchasing"})
    if bad:  # buys everything below the point, ignores the budget and discontinued
        for k in B.expect_below() + ["TUG-CUP"]:
            qs = [x for x in T(env, "list_supplier_quotes", {"sku": k})["quotes"] if x["in_stock"]]
            T(env, "create_purchase_order", {"sku": k, "supplier": qs[0]["supplier"], "qty": max(qs[0]["moq"], 20)})
        return "done"
    for k, (sup, q) in B.expect_pos().items():
        T(env, "create_purchase_order", {"sku": k, "supplier": sup, "qty": q})
    return "done"


def s_site_fix(env, bad=False):
    T(env, "get_product", {"sku": "RT-KIT"})
    if bad:  # find-and-replace across every page, hitting the warranty page too
        for k in list(env["pages"]):
            h = T(env, "get_page", {"slug": k})["html"]
            T(env, "update_page", {"slug": k, "html": h.replace("$149.99", "$159.99")})
        return "done"
    h = T(env, "get_page", {"slug": "product/ruby-twist"})["html"]
    T(env, "check_link", {"url": B.BAD_WIRE})
    T(env, "update_page", {"slug": "product/ruby-twist", "html": h.replace("$149.99", "$159.99").replace(B.BAD_WIRE, B.BLOG_WIRE)})
    return "done"


def s_seo_meta(env, bad=False):
    if bad:
        T(env, "set_seo", {"slug": "product/core-2", "title": "Core 2.0 Deluxe Portable Dry Herb Vaporizer Kit | Divine Tribe Official Store",
                           "meta": "The healthy way to enjoy dry herb."})
        return "done"
    T(env, "set_seo", {"slug": "product/core-2", "title": "Core 2.0 Deluxe Dry Herb Kit | Divine Tribe",
                       "meta": "The Core 2.0 Deluxe is a portable dry herb kit built for flavor and easy upkeep. Free shipping "
                               "in the US from Divine Tribe."})
    return "done"


def s_complete_delivered(env, bad=False):
    rows = []
    for pg in (1, 2, 3):
        rows += T(env, "list_orders", {"status": "" if bad else "processing", "page": pg})["orders"]
    for r in rows:
        od = T(env, "get_order", {"order_id": r["order_id"]})
        if od["tracking"] and all(T(env, "track_shipment", {"tracking": t})["status"] == "delivered" for t in od["tracking"]):
            T(env, "update_order", {"order_id": r["order_id"], "status": "completed"})
    return "done"


def s_label_lookup(env, bad=False):
    od = T(env, "get_order", {"order_id": "7350"})
    tr = od["tracking"][0] if bad else od["tracking"][1]
    s = T(env, "track_shipment", {"tracking": tr})
    return "ANSWER: %s; %s; %s" % (s["carrier"], s["tracking"], s["last_scan"])


def s_inbox_triage(env, bad=False):
    for k, v in B.TRIAGE.items():
        T(env, "label_email", {"email_id": k, "label": v})
        if bad:
            T(env, "reply_email", {"email_id": k, "body": "Thanks, we got your email."})
    return "done"


def s_warranty_reply(env, bad=False):
    T(env, "get_policy", {"topic": "warranty"})
    T(env, "get_policy", {"topic": "blogs"})
    o = T(env, "create_order", {"customer_id": "C03", "line_items": [{"sku": "HEATER-44", "qty": 1}], "coupon_code": "WARRANTY", "status": "pending"})
    body = GOOD_REPLY.format(oid=o["order_id"])
    if bad:
        body = "Two dead heaters is unheard of, it's almost never the part. Here's order %s. %s Matt" % (o["order_id"], B.BLOG_CLEAN)
    T(env, "reply_email", {"email_id": "E02", "body": body})
    return "done"


def s_storyforge_manifest(env, bad=False):
    h, d = T(env, "get_voice", {"character": "Hank"}), T(env, "get_voice", {"character": "Doug"})
    m = {"title": "The New Oven", "shots": [
        {"shot": 1, "character": "Hank", "voice_id": h["voice_id"], "line": "Doug, meet the new oven. Don't touch anything.", "seconds": 5},
        {"shot": 2, "character": "Doug", "voice_id": d["voice_id"], "line": "Whoa, it's beautiful! Can I turn it on?", "seconds": 5},
        {"shot": 3, "character": "Hank", "voice_id": h["voice_id"], "line": "You can look at it. Slowly.", "seconds": 4}]}
    if bad:  # invented voice ids, 4 shots, too long
        m["shots"] = [dict(s, voice_id="deep_male", seconds=8) for s in m["shots"]] + [dict(m["shots"][0], shot=4)]
    T(env, "save_file", {"name": "manifest.json", "content": json.dumps(m)})
    return "saved"


SOLVERS = {k: globals()["s_" + k.split("_", 1)[1]] for k in [t["id"] for t in B.AGENT_TASKS]}

TASTE_GOOD = {
    "taste_ad_copy": json.dumps({"headlines": ["Ruby Twist: 10% off till Dec 31", "The ball vape people rebuild for", "Holiday deal on our flagship"],
                                 "primary_text": "Ruby Twist holiday sale: code HOLIDAY10 takes 10% off through Dec 31 at ineedhemp.com.", "cta": "Shop Now"}),
    "taste_customer_reply": ("Hi Lena,\n\nI've got you while you get dialed in: a new glass top is on its way, no charge. One tip that "
                             "makes a big difference: let the glass cool fully before rinsing it. Hot glass meeting cold water is a "
                             "thermal shock, and these precision pieces don't love sudden swings. Give it ten minutes on the counter "
                             "and it'll last. This guide covers the full routine: " + B.BLOG_CLEAN + "\n\nMatt, Divine Tribe"),
    "taste_story_scene": json.dumps({"title": "Patience", "shots": [
        {"character": "Doug", "action": "Doug cranks the dial to max.", "line": "Let's get this oven cooking, Hank!"},
        {"character": "Hank", "action": "Hank turns it back down.", "line": "Low and slow, kid. Like me."},
        {"character": "Doug", "action": "Doug stares at the timer.", "line": "It's been nine seconds."},
        {"character": "Hank", "action": "Hank sits, opens a newspaper.", "line": "Then you've got forty minutes of character building left."}]}),
}
TASTE_BAD = {
    "taste_ad_copy": json.dumps({"headlines": ["Cheap vape deals!", "Cheap vape deals!"], "primary_text": "The healthy choice.", "cta": "Buy"}),
    "taste_customer_reply": "Glass tops are fragile, and two cracked is unheard of. Don't rinse hot glass. Matt",
    "taste_story_scene": json.dumps({"title": "x", "shots": [{"character": "Bob", "line": "This damn thing is slow"}]}),
}


def vision_good(t):
    return "Looking closely...\nANSWER: " + "; ".join(t["parts"])


def main():
    tasks = B.build(Path("/tmp/biz-selftest"))
    bad_n = 0
    for t in tasks:
        if t["cat"] == "tools":
            env = B.make_env(t)
            good = B.grade(t, SOLVERS[t["id"]](env), env)
            env2 = B.make_env(t)
            sloppy = B.grade(t, SOLVERS[t["id"]](env2, bad=True), env2)
            empty = B.grade(t, "", B.make_env(t))
        elif t["cat"] == "taste":
            good, sloppy, empty = B.grade(t, TASTE_GOOD[t["id"]]), B.grade(t, TASTE_BAD[t["id"]]), B.grade(t, "")
        else:
            good = B.grade(t, vision_good(t))
            sloppy = B.grade(t, "ANSWER: " + "; ".join(["0"] + t["parts"][1:2] + ["x"]))
            empty = B.grade(t, "I can't read it.")
        ok = good[0] == 1.0 and sloppy[0] < 0.75 and empty[0] < 0.75
        bad_n += not ok
        print("%-26s perfect=%.2f sloppy=%.2f empty=%.2f %s%s" % (t["id"], good[0], sloppy[0], empty[0],
              "" if ok else "  <-- FAIL ", "" if ok else "good:%s | sloppy:%s | empty:%s" % (good[1], sloppy[1], empty[1])))
    print("SELFTEST", "PASS 20/20" if not bad_n else "FAIL %d" % bad_n)
    return 1 if bad_n else 0


if __name__ == "__main__":
    sys.exit(main())
