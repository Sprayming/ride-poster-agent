"""海报模板族：mall（商城日报）、freight（运费与履约）、card_refund（权益卡退款）、brand（品牌海报）。"""

from . import brand, card_refund, freight, mall

RENDERERS = {
    "mall": mall.render,
    "freight": freight.render,
    "card_refund": card_refund.render,
    "brand": brand.render,
}
