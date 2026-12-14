"""海报模板族：battle（战报卡）与 brand（品牌海报）。"""

from . import battle, brand

RENDERERS = {"battle": battle.render, "brand": brand.render}
