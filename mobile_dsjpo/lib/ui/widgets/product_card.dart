import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../data/models/catalog.dart';
import 'motion.dart';
import 'price_view.dart';
import 'product_photo.dart';

class ProductCard extends StatelessWidget {
  const ProductCard({super.key, required this.product, this.hero = true});

  final ProductSummary product;

  /// Animation vers la fiche produit. Une seule grille par écran peut l'activer
  /// (un même produit présent deux fois donnerait deux animations identiques).
  final bool hero;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final photo = ProductPhoto(url: product.image, label: product.name);
    return Pressable(
      onTap: () => context.push('/product/${product.slug}'),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          AspectRatio(
            aspectRatio: 4 / 5,
            child: Stack(
              fit: StackFit.expand,
              children: [
                hero ? Hero(tag: 'product-${product.slug}', child: photo) : photo,
                if (product.isDiscounted) const Positioned(top: 10, left: 10, child: _Tag(label: 'PROMO', accent: true)),
                if (!product.inStock) const Positioned(top: 10, left: 10, child: _Tag(label: 'ÉPUISÉ')),
                if (product.colors.length > 1)
                  Positioned(
                    right: 10,
                    bottom: 10,
                    child: _ColorsPill(colors: product.colors.take(4).map((c) => c.color).toList()),
                  ),
              ],
            ),
          ),
          const SizedBox(height: 12),
          Text(
            product.category.name.toUpperCase(),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: theme.textTheme.labelSmall?.copyWith(color: theme.colorScheme.onSurfaceVariant, letterSpacing: 1.2, fontWeight: FontWeight.w600),
          ),
          const SizedBox(height: 4),
          Text(product.name, maxLines: 1, overflow: TextOverflow.ellipsis, style: theme.textTheme.titleSmall),
          const SizedBox(height: 4),
          PriceView(price: product.price, original: product.originalPrice),
        ],
      ),
    );
  }
}

class _Tag extends StatelessWidget {
  const _Tag({required this.label, this.accent = false});

  final String label;
  final bool accent;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return DecoratedBox(
      decoration: BoxDecoration(
        color: accent ? scheme.secondary : scheme.surface.withValues(alpha: 0.92),
        borderRadius: BorderRadius.circular(999),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
        child: Text(label, style: TextStyle(fontSize: 10, letterSpacing: 1, fontWeight: FontWeight.w800, color: accent ? scheme.onSecondary : scheme.onSurface)),
      ),
    );
  }
}

class _ColorsPill extends StatelessWidget {
  const _ColorsPill({required this.colors});

  final List<Color> colors;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return DecoratedBox(
      decoration: BoxDecoration(color: scheme.surface.withValues(alpha: 0.92), borderRadius: BorderRadius.circular(999)),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 5),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            for (final color in colors)
              Container(
                width: 12,
                height: 12,
                margin: const EdgeInsets.symmetric(horizontal: 2),
                decoration: BoxDecoration(color: color, shape: BoxShape.circle, border: Border.all(color: scheme.outlineVariant)),
              ),
          ],
        ),
      ),
    );
  }
}

/// Grille de produits adaptée à la largeur de l'écran.
class ProductGrid extends StatelessWidget {
  const ProductGrid({super.key, required this.products, this.hero = true});

  final List<ProductSummary> products;
  final bool hero;

  @override
  Widget build(BuildContext context) {
    return SliverLayoutBuilder(builder: (context, constraints) {
      final columns = (constraints.crossAxisExtent / 200).floor().clamp(2, 5);
      return SliverGrid(
        gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(
          crossAxisCount: columns,
          mainAxisSpacing: 28,
          crossAxisSpacing: 16,
          childAspectRatio: 0.54,
        ),
        // Les premières cartes apparaissent en cascade, ligne après ligne (une seule fois).
        delegate: SliverChildBuilderDelegate(
          (_, i) => FadeSlideIn(
            id: 'grid-${products[i].id}',
            delay: Duration(milliseconds: i < 12 ? (i % columns) * 50 + (i ~/ columns) * 70 : 0),
            child: ProductCard(product: products[i], hero: hero),
          ),
          childCount: products.length,
        ),
      );
    });
  }
}

/// Rangée de produits à faire défiler horizontalement.
class ProductCarousel extends StatelessWidget {
  const ProductCarousel({super.key, required this.products, this.cardWidth = 172});

  final List<ProductSummary> products;
  final double cardWidth;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: cardWidth * 5 / 4 + 92,
      child: ListView.separated(
        padding: const EdgeInsets.symmetric(horizontal: 20),
        scrollDirection: Axis.horizontal,
        itemCount: products.length,
        separatorBuilder: (_, _) => const SizedBox(width: 16),
        itemBuilder: (_, i) => FadeSlideIn(
          id: 'carousel-${products[i].id}',
          delay: Duration(milliseconds: i < 5 ? i * 60 : 0),
          child: SizedBox(width: cardWidth, child: ProductCard(product: products[i], hero: false)),
        ),
      ),
    );
  }
}
