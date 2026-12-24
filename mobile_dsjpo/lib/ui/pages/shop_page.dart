import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../../cubits/auth/auth_cubit.dart';
import '../../cubits/catalog/shop_cubit.dart';
import '../../cubits/preferences/preferences_cubit.dart';
import '../../cubits/status.dart';
import '../../data/models/catalog.dart';
import '../../utils/theme.dart';
import '../widgets/product_card.dart';
import '../widgets/motion.dart';
import '../widgets/states.dart';

class ShopPage extends StatelessWidget {
  const ShopPage({super.key});

  @override
  Widget build(BuildContext context) {
    return BlocListener<PreferencesCubit, PreferencesState>(
      listenWhen: (a, b) => a.currency != b.currency,
      listener: (context, _) => context.read<ShopCubit>().load(),
      child: Scaffold(
        body: SafeArea(
          bottom: false,
          child: BlocBuilder<ShopCubit, ShopState>(
            builder: (context, state) => switch (state.status) {
              Status.initial || Status.loading => const LoadingView(),
              Status.failure => ErrorView(message: state.error ?? '', onRetry: () => context.read<ShopCubit>().load()),
              Status.ready => RefreshIndicator(
                  onRefresh: () => context.read<ShopCubit>().load(),
                  child: _ShopContent(state: state),
                ),
            },
          ),
        ),
      ),
    );
  }
}

class _ShopContent extends StatelessWidget {
  const _ShopContent({required this.state});

  final ShopState state;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final firstName = context.select((AuthCubit c) => c.state.user?.firstName ?? '');
    final promotion = state.promotions.firstOrNull;
    final newest = state.newest.take(8).toList();
    return CustomScrollView(
      slivers: [
        // En-tête : marque, accueil personnalisé, recherche.
        SliverPadding(
          padding: const EdgeInsets.fromLTRB(20, 12, 20, 0),
          sliver: SliverToBoxAdapter(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Text('DSJPO', style: TextStyle(fontFamily: AppTheme.fontFamily, fontSize: 20, fontWeight: FontWeight.w800, letterSpacing: 5, color: theme.colorScheme.primary)),
                    const SizedBox(width: 4),
                    Container(width: 6, height: 6, decoration: const BoxDecoration(color: AppColors.orange, shape: BoxShape.circle)),
                  ],
                ),
                const SizedBox(height: 22),
                Text(firstName.isEmpty ? 'Bonjour,' : 'Bonjour $firstName,', style: theme.textTheme.titleMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
                const SizedBox(height: 4),
                Text('Trouvez la pièce\nqui vous ressemble.', style: theme.textTheme.headlineMedium),
                const SizedBox(height: 20),
                _SearchField(onTap: () => context.push('/search')),
              ],
            ),
          ),
        ),
        // Vitrine.
        SliverPadding(
          padding: const EdgeInsets.fromLTRB(20, 24, 20, 0),
          sliver: SliverToBoxAdapter(
            child: FadeSlideIn(
              id: 'shop-hero',
              child: Pressable(
                child: _HeroCard(
                  eyebrow: promotion != null ? 'OFFRE DU MOMENT' : 'NOUVELLE COLLECTION',
                  title: promotion != null ? '${promotion.name}\njusqu’à −${promotion.percentOff.round()} %' : 'Audace\n& élégance',
                  action: promotion != null ? 'En profiter' : 'Découvrir',
                  onTap: () => context.push('/products'),
                ),
              ),
            ),
          ),
        ),
        // Entrée de la vitrine 3D.
        SliverPadding(
          padding: const EdgeInsets.fromLTRB(20, 14, 20, 0),
          sliver: SliverToBoxAdapter(
            child: FadeSlideIn(id: 'shop-showcase', delay: Motion.fast, child: Pressable(child: _ShowcaseEntry(onTap: () => context.push('/showcase')))),
          ),
        ),
        if (state.categories.isNotEmpty) ...[
          const _SectionTitle(title: 'Univers'),
          SliverToBoxAdapter(
            child: SizedBox(
              height: 132,
              child: ListView.separated(
                padding: const EdgeInsets.symmetric(horizontal: 20),
                scrollDirection: Axis.horizontal,
                itemCount: state.categories.length,
                separatorBuilder: (_, _) => const SizedBox(width: 12),
                itemBuilder: (context, i) => FadeSlideIn(
                  id: 'shop-universe-${state.categories[i].id}',
                  delay: Duration(milliseconds: 240 + i * 60),
                  child: Pressable(child: _CategoryTile(category: state.categories[i], index: i)),
                ),
              ),
            ),
          ),
        ],
        if (state.featured.isNotEmpty) ...[
          const _SectionTitle(title: 'La sélection'),
          SliverToBoxAdapter(child: ProductCarousel(products: state.featured)),
        ],
        _SectionTitle(title: 'Nouveautés', action: 'Tout voir', onAction: () => context.push('/products')),
        if (newest.isEmpty)
          const SliverToBoxAdapter(
            child: MessageView(icon: Icons.inventory_2_outlined, title: 'La boutique se prépare', message: 'Les premières pièces arrivent bientôt.'),
          )
        else
          SliverPadding(padding: const EdgeInsets.symmetric(horizontal: 20), sliver: ProductGrid(products: newest)),
        const SliverToBoxAdapter(child: SizedBox(height: 40)),
      ],
    );
  }
}

class _SearchField extends StatelessWidget {
  const _SearchField({required this.onTap});

  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Material(
      color: scheme.surfaceContainer,
      borderRadius: BorderRadius.circular(16),
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 16),
          child: Row(
            children: [
              Icon(Icons.search, color: scheme.onSurfaceVariant),
              const SizedBox(width: 12),
              Text('Rechercher une pièce…', style: TextStyle(color: scheme.onSurfaceVariant, fontWeight: FontWeight.w500)),
            ],
          ),
        ),
      ),
    );
  }
}

class _HeroCard extends StatelessWidget {
  const _HeroCard({required this.eyebrow, required this.title, required this.action, required this.onTap});

  final String eyebrow;
  final String title;
  final String action;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Material(
      borderRadius: BorderRadius.circular(24),
      clipBehavior: Clip.antiAlias,
      child: Ink(
        decoration: const BoxDecoration(gradient: AppColors.heroGradient),
        child: InkWell(
          onTap: onTap,
          child: Stack(
            children: [
              // Grand nom de marque en filigrane.
              Positioned(
                right: -18,
                bottom: -26,
                child: Text(
                  'DSJPO',
                  style: TextStyle(fontFamily: AppTheme.fontFamily, fontSize: 96, fontWeight: FontWeight.w800, letterSpacing: 6, color: Colors.white.withValues(alpha: 0.06)),
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(24, 26, 24, 24),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(children: [
                      Container(width: 18, height: 2, color: AppColors.orange),
                      const SizedBox(width: 8),
                      Text(eyebrow, style: text.labelSmall?.copyWith(color: AppColors.orange, letterSpacing: 2, fontWeight: FontWeight.w800)),
                    ]),
                    const SizedBox(height: 14),
                    Text(title, style: text.headlineMedium?.copyWith(color: Colors.white, height: 1.1)),
                    const SizedBox(height: 10),
                    Text('De rien, je suis partie, j’ai osé.', style: text.bodySmall?.copyWith(color: Colors.white.withValues(alpha: 0.7), fontStyle: FontStyle.italic)),
                    const SizedBox(height: 22),
                    DecoratedBox(
                      decoration: BoxDecoration(color: AppColors.orange, borderRadius: BorderRadius.circular(999)),
                      child: Padding(
                        padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 10),
                        child: Row(mainAxisSize: MainAxisSize.min, children: [
                          Text(action, style: text.labelLarge?.copyWith(color: AppColors.navy, fontWeight: FontWeight.w800)),
                          const SizedBox(width: 6),
                          const Icon(Icons.arrow_forward, size: 18, color: AppColors.navy),
                        ]),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _CategoryTile extends StatelessWidget {
  const _CategoryTile({required this.category, required this.index});

  final Category category;
  final int index;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final text = Theme.of(context).textTheme;
    // Teintes discrètes alternées : bleu, orange très pâle, gris bleuté.
    final dark = Theme.of(context).brightness == Brightness.dark;
    final tints = dark
        ? [const Color(0xFF16254A), const Color(0xFF2A2214), AppColors.tileDark]
        : [const Color(0xFFE8EEFB), const Color(0xFFFFF1E0), AppColors.tileLight];
    return SizedBox(
      width: 128,
      child: Material(
        color: tints[index % tints.length],
        borderRadius: BorderRadius.circular(20),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: () => context.push('/products?category=${category.slug}'),
          child: Stack(
            children: [
              if (category.image != null)
                Positioned.fill(child: Image.network(category.image!, fit: BoxFit.cover, errorBuilder: (_, _, _) => const SizedBox())),
              Positioned(
                right: -6,
                top: -14,
                child: Text(category.name[0], style: TextStyle(fontFamily: AppTheme.fontFamily, fontSize: 84, fontWeight: FontWeight.w800, color: scheme.primary.withValues(alpha: 0.08))),
              ),
              Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Spacer(),
                    Text(category.name, style: text.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
                    const SizedBox(height: 4),
                    Icon(Icons.arrow_forward, size: 18, color: scheme.primary),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _SectionTitle extends StatelessWidget {
  const _SectionTitle({required this.title, this.action, this.onAction});

  final String title;
  final String? action;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) {
    return SliverPadding(
      padding: const EdgeInsets.fromLTRB(20, 32, 8, 14),
      sliver: SliverToBoxAdapter(child: SectionHeader(title: title, actionLabel: action, onAction: onAction)),
    );
  }
}

class _ShowcaseEntry extends StatelessWidget {
  const _ShowcaseEntry({required this.onTap});

  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Semantics(
      button: true,
      label: 'La vitrine 3D : faites tourner les pièces',
      excludeSemantics: true,
      child: Material(
        color: theme.colorScheme.surfaceContainer,
        borderRadius: BorderRadius.circular(20),
        child: InkWell(
          borderRadius: BorderRadius.circular(20),
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.all(18),
            child: Row(
              children: [
                Container(
                  width: 48,
                  height: 48,
                  decoration: BoxDecoration(color: theme.colorScheme.primary, borderRadius: BorderRadius.circular(14)),
                  child: Icon(Icons.view_in_ar_outlined, color: theme.colorScheme.onPrimary),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('La vitrine 3D', style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
                      const SizedBox(height: 2),
                      Text('Faites tourner les pièces, essayez les looks.', style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
                    ],
                  ),
                ),
                Icon(Icons.arrow_forward, color: theme.colorScheme.secondary),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
