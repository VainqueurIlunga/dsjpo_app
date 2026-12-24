from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.catalog.queries import sellable_products
from apps.catalog.tree import CategoryTree


class StaticSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return ["storefront:home", "storefront:catalog", "storefront:legal_terms", "storefront:legal_privacy", "storefront:legal_notice"]

    def location(self, item):
        return reverse(item)


class CategorySitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return CategoryTree().visible()

    def location(self, category):
        return reverse("storefront:category", args=[category.slug])


class ProductSitemap(Sitemap):
    changefreq = "daily"
    priority = 0.9

    def items(self):
        return sellable_products(CategoryTree()).order_by("-updated_at")

    def location(self, product):
        return reverse("storefront:product", args=[product.slug])

    def lastmod(self, product):
        return product.updated_at


SITEMAPS = {"pages": StaticSitemap, "categories": CategorySitemap, "products": ProductSitemap}
