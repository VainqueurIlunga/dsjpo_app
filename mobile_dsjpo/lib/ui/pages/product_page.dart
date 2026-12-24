import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../../core/api/api_exception.dart';
import '../../cubits/auth/auth_cubit.dart';
import '../../cubits/cart/cart_cubit.dart';
import '../../cubits/catalog/product_detail_cubit.dart';
import '../../cubits/preferences/preferences_cubit.dart';
import '../../cubits/status.dart';
import '../../data/models/catalog.dart';
import '../../data/repositories/catalog_repository.dart';
import '../../utils/theme.dart';
import '../widgets/motion.dart';
import '../widgets/price_view.dart';
import '../widgets/product_options.dart';
import '../widgets/product_photo.dart';
import '../widgets/states.dart';
import '../widgets/turntable.dart';

class ProductPage extends StatelessWidget {
  const ProductPage({super.key, required this.slug});

  final String slug;

  @override
  Widget build(BuildContext context) {
    return BlocProvider(
      create: (context) => ProductDetailCubit(context.read<CatalogRepository>())..load(slug),
      child: BlocListener<PreferencesCubit, PreferencesState>(
        listenWhen: (a, b) => a.currency != b.currency,
        listener: (context, _) => context.read<ProductDetailCubit>().load(slug),
        child: BlocBuilder<ProductDetailCubit, ProductDetailState>(
          builder: (context, state) => Scaffold(
            appBar: state.status == Status.ready ? null : AppBar(),
            body: switch (state.status) {
              Status.initial || Status.loading => const LoadingView(),
              Status.failure => ErrorView(message: state.error ?? '', onRetry: () => context.read<ProductDetailCubit>().load(slug)),
              Status.ready => _ProductBody(state: state),
            },
            bottomNavigationBar: state.product == null ? null : _AddToCartBar(state: state),
          ),
        ),
      ),
    );
  }
}

class _ProductBody extends StatelessWidget {
  const _ProductBody({required this.state});

  final ProductDetailState state;

  @override
  Widget build(BuildContext context) {
    final product = state.product!;
    final theme = Theme.of(context);
    final cubit = context.read<ProductDetailCubit>();
    final variant = state.variant;
    return CustomScrollView(
      slivers: [
        SliverToBoxAdapter(child: _Gallery(product: product, images: state.images, view: product.viewFor(state.color))),
        SliverPadding(
          padding: const EdgeInsets.fromLTRB(24, 24, 24, 32),
          sliver: SliverList.list(
            children: [
              Text(
                product.breadcrumb.map((c) => c.name).join('  ·  ').toUpperCase(),
                style: theme.textTheme.labelSmall?.copyWith(color: theme.colorScheme.onSurfaceVariant, letterSpacing: 1.4, fontWeight: FontWeight.w600),
              ),
              const SizedBox(height: 8),
              Text(product.name, style: theme.textTheme.headlineSmall),
              const SizedBox(height: 10),
              PriceView(
                price: variant?.price ?? product.price,
                original: variant != null ? variant.originalPrice : product.originalPrice,
                large: true,
                prefix: variant == null && product.variants.map((v) => v.price).toSet().length > 1 ? 'À partir de ' : null,
              ),
              if (product.needsColor) ...[
                const SizedBox(height: 28),
                OptionTitle(title: 'Couleur', value: state.color?.name),
                const SizedBox(height: 12),
                Wrap(
                  spacing: 14,
                  runSpacing: 12,
                  children: [
                    for (final color in product.colors)
                      ColorDot(color: color, selected: state.color == color, available: state.isColorAvailable(color), onTap: () => cubit.selectColor(color)),
                  ],
                ),
              ],
              if (product.needsSize) ...[
                const SizedBox(height: 28),
                OptionTitle(title: 'Taille', value: state.size?.name),
                const SizedBox(height: 12),
                Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  children: [
                    for (final size in product.sizes)
                      SizeBox(
                        label: size.name,
                        selected: state.size == size,
                        available: state.isSizeAvailable(size),
                        onTap: () => cubit.selectSize(size),
                      ),
                  ],
                ),
              ],
              if (variant != null && !variant.inStock) ...[
                const SizedBox(height: 14),
                Text('Cette combinaison est épuisée.', style: TextStyle(color: theme.colorScheme.error, fontWeight: FontWeight.w600)),
              ],
              if (product.description.isNotEmpty) ...[
                const SizedBox(height: 32),
                const Divider(),
                const SizedBox(height: 24),
                Text('Description', style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                const SizedBox(height: 10),
                Text(product.description, style: theme.textTheme.bodyMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant, height: 1.6)),
              ],
              const SizedBox(height: 28),
              _Reassurance(),
            ],
          ),
        ),
      ],
    );
  }
}

class _Gallery extends StatefulWidget {
  const _Gallery({required this.product, required this.images, this.view});

  final ProductDetail product;
  final List<ProductImage> images;

  /// Vue 3D du coloris choisi (null si la pièce n'a pas de photo détourée).
  final ShowcaseView? view;

  @override
  State<_Gallery> createState() => _GalleryState();
}

class _GalleryState extends State<_Gallery> {
  int _page = 0;

  /// Vue 3D par défaut quand la pièce en a une ; « Photos » pour la galerie classique.
  bool _photos = false;

  @override
  Widget build(BuildContext context) {
    final product = widget.product;
    final images = widget.images;
    final scheme = Theme.of(context).colorScheme;
    final top = MediaQuery.paddingOf(context).top;
    final view = widget.view;
    final in3d = view != null && !_photos;
    return AspectRatio(
      aspectRatio: 4 / 5,
      child: Stack(
        fit: StackFit.expand,
        children: [
          ClipRRect(
            borderRadius: const BorderRadius.vertical(bottom: Radius.circular(28)),
            child: in3d
                ? Hero(
                    tag: 'product-${product.slug}',
                    flightShuttleBuilder: (_, _, _, _, _) => ProductPhoto(url: product.image, label: product.name, radius: 0),
                    child: DecoratedBox(
                      decoration: const BoxDecoration(
                        gradient: RadialGradient(center: Alignment(0, -1), radius: 1.4, colors: [Colors.white, Color(0xFFF3F5FA), Color(0xFFE9EDF7)], stops: [0, 0.6, 1]),
                      ),
                      child: Padding(
                        padding: EdgeInsets.fromLTRB(8, top + 60, 8, 56),
                        child: Turntable(view: view, label: product.name),
                      ),
                    ),
                  )
                : images.isEmpty
                ? Hero(tag: 'product-${product.slug}', child: ProductPhoto(url: product.image, label: product.name, radius: 0))
                : PageView.builder(
                    itemCount: images.length,
                    onPageChanged: (i) => setState(() => _page = i),
                    itemBuilder: (_, i) {
                      final photo = ProductPhoto(url: images[i].url, label: product.name, radius: 0);
                      return i == 0 ? Hero(tag: 'product-${product.slug}', child: photo) : photo;
                    },
                  ),
          ),
          Positioned(
            top: top + 8,
            left: 16,
            child: _RoundButton(icon: Icons.arrow_back, tooltip: 'Retour', onTap: () => context.canPop() ? context.pop() : context.go('/shop')),
          ),
          Positioned(
            top: top + 8,
            right: 16,
            child: _RoundButton(icon: Icons.shopping_bag_outlined, tooltip: 'Panier', onTap: () => context.go('/cart')),
          ),
          if (view != null)
            Positioned(
              bottom: 14,
              right: 16,
              child: _ViewSwitch(photos: _photos, onChanged: (photos) => setState(() => _photos = photos)),
            ),
          if (!in3d && images.length > 1)
            Positioned(
              bottom: 16,
              left: 0,
              right: 0,
              child: Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  for (var i = 0; i < images.length; i++)
                    AnimatedContainer(
                      duration: const Duration(milliseconds: 200),
                      margin: const EdgeInsets.symmetric(horizontal: 3),
                      width: i == _page ? 18 : 6,
                      height: 6,
                      decoration: BoxDecoration(color: i == _page ? scheme.primary : scheme.surface.withValues(alpha: 0.8), borderRadius: BorderRadius.circular(3)),
                    ),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

/// Bascule « 3D / Photos » de la fiche produit.
class _ViewSwitch extends StatelessWidget {
  const _ViewSwitch({required this.photos, required this.onChanged});

  final bool photos;
  final ValueChanged<bool> onChanged;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    Widget option(String label, bool value) {
      final selected = photos == value;
      return Semantics(
        button: true,
        selected: selected,
        child: GestureDetector(
          onTap: () => onChanged(value),
          child: AnimatedContainer(
            duration: Motion.fast,
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
            decoration: BoxDecoration(color: selected ? scheme.primary : Colors.transparent, borderRadius: BorderRadius.circular(999)),
            child: Text(label, style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13, color: selected ? scheme.onPrimary : AppColors.navy)),
          ),
        ),
      );
    }

    return DecoratedBox(
      decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.9), borderRadius: BorderRadius.circular(999)),
      child: Padding(padding: const EdgeInsets.all(3), child: Row(mainAxisSize: MainAxisSize.min, children: [option('3D', false), option('Photos', true)])),
    );
  }
}

class _RoundButton extends StatelessWidget {
  const _RoundButton({required this.icon, required this.tooltip, required this.onTap});

  final IconData icon;
  final String tooltip;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Material(
      color: scheme.surface.withValues(alpha: 0.92),
      shape: const CircleBorder(),
      elevation: 0,
      child: IconButton(tooltip: tooltip, icon: Icon(icon, size: 22), color: scheme.onSurface, onPressed: onTap),
    );
  }
}

class _Reassurance extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    Widget item(IconData icon, String text) => Padding(
          padding: const EdgeInsets.symmetric(vertical: 6),
          child: Row(children: [
            Icon(icon, size: 20, color: theme.colorScheme.primary),
            const SizedBox(width: 12),
            Expanded(child: Text(text, style: theme.textTheme.bodyMedium)),
          ]),
        );
    return DecoratedBox(
      decoration: BoxDecoration(color: theme.colorScheme.surfaceContainer, borderRadius: BorderRadius.circular(20)),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(children: [
          item(Icons.local_shipping_outlined, 'Livraison à domicile dans votre commune'),
          item(Icons.storefront_outlined, 'Retrait gratuit en boutique'),
          item(Icons.payments_outlined, 'Paiement en francs congolais ou en dollars'),
        ]),
      ),
    );
  }
}

class _AddToCartBar extends StatefulWidget {
  const _AddToCartBar({required this.state});

  final ProductDetailState state;

  @override
  State<_AddToCartBar> createState() => _AddToCartBarState();
}

class _AddToCartBarState extends State<_AddToCartBar> {
  bool _adding = false;

  Future<void> _add() async {
    final variant = widget.state.variant!;
    if (!context.read<AuthCubit>().state.isAuthenticated) {
      final location = GoRouterState.of(context).uri.toString();
      context.push('/login?from=${Uri.encodeComponent(location)}');
      return;
    }
    setState(() => _adding = true);
    try {
      await context.read<CartCubit>().add(variant.id);
      if (!mounted) return;
      showMessage(context, 'Ajouté au panier', action: SnackBarAction(label: 'Voir le panier', onPressed: () => context.go('/cart')));
    } on ApiException catch (error) {
      if (mounted) showMessage(context, error.message);
    } finally {
      if (mounted) setState(() => _adding = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final state = widget.state;
    final product = state.product!;
    final variant = state.variant;
    final String label;
    if (!product.inStock) {
      label = 'Épuisé';
    } else if (variant == null) {
      label = product.needsColor && state.color == null ? 'Choisissez une couleur' : 'Choisissez une taille';
    } else if (!variant.inStock) {
      label = 'Épuisé';
    } else {
      label = 'Ajouter au panier';
    }
    final enabled = variant != null && variant.inStock && !_adding;
    final price = variant?.price ?? product.price;
    return DecoratedBox(
      decoration: BoxDecoration(color: theme.colorScheme.surface, border: Border(top: BorderSide(color: theme.colorScheme.outlineVariant))),
      child: SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(24, 12, 20, 12),
          child: Row(
            children: [
              Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Prix', style: theme.textTheme.labelSmall?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
                  SoftSwitch(child: Text(price.format(), key: ValueKey(price.format()), style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w800))),
                ],
              ),
              const SizedBox(width: 16),
              Expanded(
                child: FilledButton(
                  onPressed: enabled ? _add : null,
                  child: _adding
                      ? const SizedBox(height: 20, width: 20, child: CircularProgressIndicator(strokeWidth: 2))
                      : SoftSwitch(child: Text(label, key: ValueKey(label), maxLines: 1, overflow: TextOverflow.ellipsis)),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
