"""Site web DSJPO. Toutes les règles commerciales viennent des services partagés avec l'API."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.views import LoginView, PasswordResetConfirmView, PasswordResetView
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import transaction
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from rest_framework.exceptions import ValidationError

from apps.accounts.serializers import RegisterSerializer
from apps.accounts.services import RESET_TEMPLATES, delete_account, revoke_sessions
from apps.cart.models import CartItem
from apps.cart.services import add_item, cart_summary, get_cart, set_quantity
from apps.catalog.filters import ProductFilterSerializer
from apps.catalog.models import Color, Size
from apps.catalog.product_serializers import ProductDetailSerializer, ProductListSerializer
from apps.catalog.queries import filter_products, sellable_products
from apps.catalog.showcase import showcase_data
from apps.catalog.tree import CategoryTree
from apps.currency.models import Currency
from apps.currency.services import ExchangeRateUnavailable, current_rate
from apps.orders.models import Order
from apps.orders.serializers import CheckoutSerializer, OrderDetailSerializer, OrderListSerializer, QuoteRequestSerializer, quote_data
from apps.orders.services import build_quote, cancel_by_customer, place_order
from apps.payments.manual import awaiting_proof, submit_proof
from apps.payments.models import MobileMoneyOperator
from apps.payments.providers import all_providers
from apps.payments.serializers import PaymentProofSubmitSerializer
from apps.payments.services import start_payment, validate_method
from apps.promotions.models import CatalogPromotion
from apps.shipping.models import Address, DeliveryZone, PickupPoint
from apps.shipping.serializers import AddressSerializer
from apps.shipping.services import create_address

from .utils import SESSION_CURRENCY, get_currency, serializer_context

SORT_LABELS = {"newest": "Nouveautés", "price": "Prix croissant", "-price": "Prix décroissant", "name": "Nom"}


def error_messages(exc):
    """Messages lisibles d'une ValidationError (dict, liste ou texte)."""
    detail = exc.detail if isinstance(exc, ValidationError) else exc

    def flatten(value):
        if isinstance(value, dict):
            return [m for v in value.values() for m in flatten(v)]
        if isinstance(value, (list, tuple)):
            return [m for v in value for m in flatten(v)]
        return [str(value)]

    return flatten(detail)


def field_errors(exc):
    detail = exc.detail if isinstance(exc, ValidationError) else {}
    if not isinstance(detail, dict):
        return {"general": error_messages(exc)}
    errors = {key: error_messages(ValidationError(value)) for key, value in detail.items()}
    if "non_field_errors" in errors:
        errors["general"] = errors.pop("non_field_errors")
    return errors


def safe_next(request, fallback):
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return target
    return fallback


# --- Vitrine ---------------------------------------------------------------------


def home(request):
    tree = CategoryTree()
    context = serializer_context(request, tree=tree)
    products = sellable_products(tree)
    # Chaque univers est illustré par la photo d'un de ses produits.
    universes = []
    for root in tree.roots():
        first = filter_products(products, tree, {"category": root.slug}).filter(images__isnull=False).first()
        universes.append({"category": root, "image": first.images.all()[0].image.url if first else None})
    hero = filter_products(products, tree, {"featured": True}).filter(images__isnull=False).first()
    return render(request, "storefront/home.html", {
        "universes": universes,
        "hero_image": hero.images.all()[0].image.url if hero else None,
        "featured": ProductListSerializer(filter_products(products, tree, {"featured": True})[:8], many=True, context=context).data,
        "newest": ProductListSerializer(filter_products(products, tree, {})[:8], many=True, context=context).data,
        "promotion": CatalogPromotion.objects.active().first(),
    })


def catalog(request, slug=None):
    tree = CategoryTree()
    category = None
    if slug:
        category = tree.get(slug)
        if category is None:
            raise Http404
    params = request.GET.copy()
    if slug:
        params["category"] = slug
    filters = ProductFilterSerializer(data=params)
    data = filters.validated_data if filters.is_valid() else {"category": slug} if slug else {}
    data.setdefault("ordering", "newest")

    page = Paginator(filter_products(sellable_products(tree), tree, data), 24).get_page(request.GET.get("page"))
    context = serializer_context(request, tree=tree)
    return render(request, "storefront/catalog.html", {
        "category": category,
        "breadcrumb": (tree.ancestors(category) + [category]) if category else [],
        "subcategories": tree.children_of(category) if category else tree.roots(),
        "products": ProductListSerializer(page.object_list, many=True, context=context).data,
        "page": page,
        "filters": data,
        "query": request.GET.get("q", ""),
        "sizes": Size.objects.all(),
        "colors": Color.objects.all(),
        "sorts": SORT_LABELS.items(),
        "title": category.name if category else ("Recherche" if request.GET.get("q") else "Toute la boutique"),
    })


def product(request, slug):
    tree = CategoryTree()
    item = get_object_or_404(sellable_products(tree), slug=slug)

    if request.method == "POST":
        if not request.user.is_authenticated:
            messages.info(request, "Connectez-vous pour ajouter des pièces à votre panier.")
            return redirect(f"{reverse('storefront:login')}?next={request.path}")
        size_id = request.POST.get("size") or None
        color_id = request.POST.get("color") or None
        variant = next(
            (v for v in item.active_variants if str(v.size_id or "") == str(size_id or "") and str(v.color_id or "") == str(color_id or "")),
            None,
        )
        if variant is None:
            messages.error(request, "Choisissez une couleur et une taille disponibles.")
        else:
            try:
                add_item(get_cart(request.user), variant.pk, int(request.POST.get("quantity") or 1))
                messages.success(request, f"{item.name} a été ajouté à votre panier.")
                return redirect("storefront:cart" if "buy_now" in request.POST else request.path)
            except (ValidationError, ValueError) as exc:
                messages.error(request, " ".join(error_messages(exc)))

    context = serializer_context(request, tree=tree)
    data = ProductDetailSerializer(item, context=context).data
    related = filter_products(sellable_products(tree), tree, {"category": item.category.slug}).exclude(pk=item.pk)[:4]
    variants = [
        {"size": v["size"]["id"] if v["size"] else None, "color": v["color"]["id"] if v["color"] else None,
         "in_stock": v["in_stock"], "price": v["price"], "original_price": v["original_price"]}
        for v in data["variants"]
    ]
    return render(request, "storefront/product.html", {
        "product": data,
        "variants": variants,
        "price_varies": len({v["price"]["amount"] for v in variants}) > 1,
        "related": ProductListSerializer(related, many=True, context=context).data,
    })


def vitrine(request):
    """Vitrine 3D : mêmes données que l'API `catalog/showcase/`."""
    tree = CategoryTree()
    data = showcase_data(tree, serializer_context(request, tree=tree))
    return render(request, "storefront/vitrine.html", {
        "showcase": data,
        "is_empty": not (data["looks"] or data["rack"] or data["floating"]),
    })


@require_POST
def quick_add(request):
    """Ajout au panier sans quitter la page (vitrine). Réponse JSON."""
    if not request.user.is_authenticated:
        login_url = f"{reverse('storefront:login')}?next={safe_next(request, reverse('storefront:vitrine'))}"
        return JsonResponse({"error": "Connectez-vous pour ajouter des pièces à votre panier.", "login": login_url}, status=401)
    try:
        variant_id = int(request.POST.get("variant") or 0)
        quantity = int(request.POST.get("quantity") or 1)
        add_item(get_cart(request.user), variant_id, quantity)
    except (ValidationError, ValueError) as exc:
        messages_ = error_messages(exc) if isinstance(exc, ValidationError) else ["Choix invalide."]
        return JsonResponse({"error": " ".join(messages_)}, status=400)
    count = sum(CartItem.objects.filter(cart__user=request.user).values_list("quantity", flat=True))
    return JsonResponse({"count": count})


@require_POST
def set_currency(request):
    code = request.POST.get("currency", Currency.CDF)
    if code in Currency.values:
        try:
            if code != Currency.CDF:
                current_rate()
            request.session[SESSION_CURRENCY] = code
        except ExchangeRateUnavailable:
            messages.error(request, "L’affichage en dollars est momentanément indisponible.")
    return redirect(safe_next(request, reverse("storefront:home")))


# --- Panier ----------------------------------------------------------------------


@login_required
def cart(request):
    cart_obj = get_cart(request.user)
    if request.method == "POST":
        item = get_object_or_404(CartItem, pk=request.POST.get("item"), cart__user=request.user)
        try:
            if request.POST.get("action") == "remove":
                item.delete()
            else:
                set_quantity(item, int(request.POST.get("quantity") or 1))
        except (ValidationError, ValueError) as exc:
            messages.error(request, " ".join(error_messages(exc)))
        return redirect("storefront:cart")
    return render(request, "storefront/cart.html", {"cart": cart_summary(cart_obj, serializer_context(request))})


# --- Commande --------------------------------------------------------------------


def _checkout_defaults(request, addresses, points):
    default_address = next((a for a in addresses if a.is_default), addresses[0] if addresses else None)
    return {
        "delivery_method": "home" if addresses or not points else "pickup",
        "address": default_address.pk if default_address else None,
        "pickup_point": points[0].pk if len(points) == 1 else None,
        "currency": get_currency(request),
        "recipient_phone": request.user.phone,
        "payment_method": None,
        "coupon": "",
        "note": "",
    }


@login_required
def checkout(request):
    cart_obj = get_cart(request.user)
    if not cart_obj.items.exists():
        messages.info(request, "Votre panier est vide.")
        return redirect("storefront:cart")
    addresses = list(Address.objects.filter(user=request.user).select_related("zone"))
    points = list(PickupPoint.objects.filter(is_active=True))
    values = _checkout_defaults(request, addresses, points)
    errors, quote = {}, None

    if request.method == "POST":
        values.update({k: request.POST.get(k, "") for k in ("delivery_method", "address", "pickup_point", "currency", "recipient_phone", "payment_method", "coupon", "note")})
        placing = request.POST.get("action") == "place"
        payload = {k: v for k, v in values.items() if v not in (None, "")}
        serializer = (CheckoutSerializer if placing else QuoteRequestSerializer)(data=payload)
        try:
            serializer.is_valid(raise_exception=True)
            data = serializer.validated_data
            if placing:
                validate_method(data["payment_method"], data["currency"])
                with transaction.atomic():
                    order = place_order(request.user, data)
                    start_payment(order, data["payment_method"], request)
                return redirect(f"{reverse('storefront:order', args=[order.reference])}?nouvelle=1")
            quote = quote_data(build_quote(request.user, data))
        except ValidationError as exc:
            errors = field_errors(exc)
    else:
        try:
            if values["address"] or values["pickup_point"]:
                payload = {k: v for k, v in values.items() if v not in (None, "")}
                quote = quote_data(build_quote(request.user, QuoteRequestSerializer(data=payload).run_validation(payload)))
        except ValidationError as exc:
            errors = field_errors(exc)

    currency = values["currency"] or Currency.CDF
    methods = [p for p in all_providers().values() if currency in p.currencies]
    if not values["payment_method"] and methods:
        values["payment_method"] = methods[0].code
    return render(request, "storefront/checkout.html", {
        "cart": cart_summary(cart_obj, serializer_context(request)),
        "addresses": addresses,
        "points": points,
        "methods": methods,
        "values": values,
        "errors": errors,
        "quote": quote,
        "currencies": Currency.choices,
    })


# --- Compte et commandes -----------------------------------------------------------


@login_required
def account(request):
    orders = Order.objects.filter(user=request.user).prefetch_related("items")[:50]
    return render(request, "storefront/account/orders.html", {
        "orders": OrderListSerializer(orders, many=True).data,
        "addresses": Address.objects.filter(user=request.user).select_related("zone"),
    })


@login_required
def order(request, reference):
    obj = get_object_or_404(Order.objects.prefetch_related("items", "history", "payments"), reference=reference, user=request.user)
    if request.method == "POST":
        try:
            if request.POST.get("action") == "cancel":
                cancel_by_customer(obj, request.user)
                messages.success(request, "Votre commande a été annulée.")
            elif request.POST.get("action") == "pay":
                start_payment(obj, request.POST.get("payment_method", ""), request)
                messages.success(request, "Nouveau paiement lancé.")
            elif request.POST.get("action") == "proof":
                serializer = PaymentProofSubmitSerializer(data={**request.POST.dict(), "image": request.FILES.get("image")})
                serializer.is_valid(raise_exception=True)
                submit_proof(obj, request.user, **serializer.validated_data)
                messages.success(request, "Merci ! Votre preuve de paiement est en cours de vérification.")
        except ValidationError as exc:
            messages.error(request, " ".join(error_messages(exc)))
        return redirect("storefront:order", reference=reference)
    obj = Order.objects.prefetch_related("items", "history", "payments").get(pk=obj.pk)
    data = OrderDetailSerializer(obj).data
    latest = data["payments"][0] if data["payments"] else None
    can_retry = obj.status == Order.Status.PENDING and obj.payment_status == Order.PaymentStatus.UNPAID and (latest is None or latest["status"] in ("failed", "cancelled"))
    return render(request, "storefront/account/order.html", {
        "order": data,
        "just_placed": request.GET.get("nouvelle") == "1",
        "can_retry": can_retry,
        "methods": [p for p in all_providers().values() if obj.currency in p.currencies],
        "awaiting_proof": awaiting_proof(obj) is not None,
        "operators": MobileMoneyOperator.choices,
    })


@login_required
def address_new(request):
    errors, values = {}, {}
    if request.method == "POST":
        values = {k: request.POST.get(k, "").strip() for k in ("full_name", "phone", "zone", "street", "neighborhood", "landmark", "label", "latitude", "longitude")}
        payload = {k: v for k, v in values.items() if v or k not in ("latitude", "longitude")}
        serializer = AddressSerializer(data=payload)
        if serializer.is_valid():
            create_address(request.user, serializer.validated_data)
            messages.success(request, "Adresse enregistrée.")
            return redirect(safe_next(request, reverse("storefront:account")))
        errors = {k: [str(m) for m in v] for k, v in serializer.errors.items()}
    else:
        values = {"full_name": request.user.get_full_name(), "phone": request.user.phone or "+243"}
    return render(request, "storefront/account/address_form.html", {
        "zones": DeliveryZone.objects.filter(is_active=True), "values": values, "errors": errors,
        "map_center": settings.SHOP_MAP_CENTER,
        "next": request.GET.get("next") or request.POST.get("next", ""),
    })


@login_required
@require_POST
def address_delete(request, pk):
    address = get_object_or_404(Address, pk=pk, user=request.user)
    address.delete()
    messages.success(request, "Adresse supprimée.")
    return redirect("storefront:account")


# --- Connexion / inscription -------------------------------------------------------


def _too_many_attempts(request, scope):
    """Limite simple : 10 tentatives par minute et par adresse IP."""
    key = f"web-{scope}:{request.META.get('REMOTE_ADDR', '')}"
    attempts = cache.get(key, 0) + 1
    cache.set(key, attempts, 60)
    return attempts > 10


class SignInView(LoginView):
    template_name = "storefront/auth/login.html"
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        if _too_many_attempts(request, "login"):
            messages.error(request, "Trop de tentatives. Réessayez dans une minute.")
            return redirect(request.get_full_path())
        return super().post(request, *args, **kwargs)


def register(request):
    if request.user.is_authenticated:
        return redirect("storefront:home")
    errors, values = {}, {}
    if request.method == "POST":
        if _too_many_attempts(request, "register"):
            messages.error(request, "Trop de tentatives. Réessayez dans une minute.")
            return redirect(request.get_full_path())
        values = {k: request.POST.get(k, "").strip() for k in ("email", "first_name", "last_name", "phone")}
        payload = {**{k: v for k, v in values.items() if v and v != "+243"}, "password": request.POST.get("password", "")}
        serializer = RegisterSerializer(data=payload)  # mêmes règles que l'inscription dans l'app
        try:
            serializer.is_valid(raise_exception=True)
            user = serializer.save()
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            messages.success(request, f"Bienvenue chez DSJPO, {user.first_name} !")
            return redirect(safe_next(request, reverse("storefront:home")))
        except ValidationError as exc:
            errors = field_errors(exc)
    return render(request, "storefront/auth/register.html", {"values": values, "errors": errors, "next": request.GET.get("next", "")})


# --- Mot de passe oublié -----------------------------------------------------------


class ForgotPasswordView(PasswordResetView):
    template_name = "storefront/auth/password_forgot.html"
    success_url = "/mot-de-passe/envoye/"
    subject_template_name = RESET_TEMPLATES["subject_template_name"]
    email_template_name = RESET_TEMPLATES["email_template_name"]
    html_email_template_name = RESET_TEMPLATES["html_email_template_name"]

    def post(self, request, *args, **kwargs):
        if _too_many_attempts(request, "reset"):
            messages.error(request, "Trop de tentatives. Réessayez dans une minute.")
            return redirect(request.path)
        return super().post(request, *args, **kwargs)


class RevokingSetPasswordForm(SetPasswordForm):
    """Nouveau mot de passe : les sessions ouvertes dans l'application sont révoquées."""

    def save(self, commit=True):
        user = super().save(commit)
        revoke_sessions(user)
        return user


class ResetPasswordView(PasswordResetConfirmView):
    template_name = "storefront/auth/password_reset.html"
    form_class = RevokingSetPasswordForm
    success_url = "/mot-de-passe/termine/"


# --- Suppression du compte ---------------------------------------------------------


@login_required
def account_delete(request):
    if request.method == "POST":
        try:
            delete_account(request.user, request.POST.get("password", ""))
        except ValidationError as exc:
            messages.error(request, " ".join(error_messages(exc)))
            return redirect("storefront:account_delete")
        logout(request)
        messages.success(request, "Votre compte a été supprimé. Merci d’avoir fait confiance à DSJPO.")
        return redirect("storefront:home")
    return render(request, "storefront/account/delete.html")
