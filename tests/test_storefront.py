"""Storefront collector: page parsing and block detection, tested without opening Amazon."""

from tone_signal import storefront

ROOT_URL = "https://www.amazon.com/stores/Logitech/page/01EFDE77-7D1A-41D7-9EEA-7C2FA22AB12F"


def test_products_are_found_in_dp_and_gp_links_with_the_longest_title():
    links = [
        {"href": "/dp/B00N1YPXW2?ref=x", "text": ""},
        {"href": "https://www.amazon.com/Logitech-Mouse/dp/B00N1YPXW2/ref=y", "text": "Logitech G502  Gaming Mouse"},
        {"href": "/gp/product/B07W5JKB8Z", "text": "MX Master 3"},
        {"href": "/stores/page/ABC", "text": "not a product"},
        {"href": "/dp/short", "text": "bad id"},
    ]
    assert storefront.extract_products(links) == {
        "B00N1YPXW2": "Logitech G502 Gaming Mouse",
        "B07W5JKB8Z": "MX Master 3",
    }


def test_store_sub_pages_are_deduplicated_and_tracking_is_dropped():
    links = [
        {"href": "/stores/Logitech/MX/page/0205C4C2-F17F-4CE1-B386-FEC4375B2BF1?ref_=ast_bln", "text": "MX"},
        {"href": "/stores/page/0205c4c2-f17f-4ce1-b386-fec4375b2bf1", "text": "MX again"},
        {"href": "/dp/B00N1YPXW2", "text": "product"},
    ]
    assert storefront.extract_store_pages(links, ROOT_URL) == [
        "https://www.amazon.com/stores/Logitech/MX/page/0205C4C2-F17F-4CE1-B386-FEC4375B2BF1"
    ]


def test_clean_store_url_removes_the_query_string():
    dirty = "https://www.amazon.com/stores/LogitechG/page/0F4BFDF6-CD4A-4A8C-83A2-3104165D740C?lp_asin=B00N1YPXW2&store_ref=x"
    assert storefront.clean_store_url(dirty) == (
        "https://www.amazon.com/stores/LogitechG/page/0F4BFDF6-CD4A-4A8C-83A2-3104165D740C"
    )
    assert storefront.store_page_id(dirty) == "0F4BFDF6-CD4A-4A8C-83A2-3104165D740C"


def test_block_pages_are_recognised():
    reason = storefront.block_reason
    assert reason(ROOT_URL, "Logitech", "Shop mice and keyboards", 200) is None
    assert reason("https://www.amazon.com/ap/signin?x=1", "Amazon Sign-In", "", 200)
    assert reason("https://www.amazon.com/errors/validateCaptcha", "Amazon.com", "", 200)
    assert reason(ROOT_URL, "Amazon.com", "Enter the characters you see below", 200)
    assert reason(ROOT_URL, "Access restricted", "", 200)
    assert reason(ROOT_URL, "Sorry!", "Something went wrong", 503)
