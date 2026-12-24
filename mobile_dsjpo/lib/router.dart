import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import 'cubits/auth/auth_cubit.dart';
import 'cubits/cart/cart_cubit.dart';
import 'cubits/preferences/preferences_cubit.dart';
import 'data/models/order.dart';
import 'ui/pages/account_pages.dart';
import 'ui/pages/address_form_page.dart';
import 'ui/pages/auth_pages.dart';
import 'ui/pages/cart_page.dart';
import 'ui/pages/checkout_page.dart';
import 'ui/pages/orders_pages.dart';
import 'ui/pages/product_list_page.dart';
import 'ui/pages/product_page.dart';
import 'ui/pages/shop_page.dart';
import 'ui/pages/showcase_page.dart';
import 'ui/pages/welcome_page.dart';
import 'ui/widgets/motion.dart';

/// Pages réservées aux clients connectés.
bool _isProtected(String location) =>
    location == '/checkout' || location.startsWith('/orders') || location.startsWith('/account/');

GoRouter buildRouter({required AuthCubit auth, required PreferencesCubit preferences}) {
  return GoRouter(
    initialLocation: preferences.state.welcomeSeen ? '/shop' : '/welcome',
    refreshListenable: _StreamListenable(auth.stream),
    redirect: (context, state) {
      if (_isProtected(state.matchedLocation) && auth.state.status == AuthStatus.unauthenticated) {
        return '/login?from=${Uri.encodeComponent(state.uri.toString())}';
      }
      return null;
    },
    routes: [
      GoRoute(path: '/welcome', builder: (_, _) => const WelcomePage()),
      StatefulShellRoute.indexedStack(
        builder: (context, state, shell) => _MainShell(shell: shell),
        branches: [
          StatefulShellBranch(routes: [GoRoute(path: '/shop', builder: (_, _) => const ShopPage())]),
          StatefulShellBranch(routes: [GoRoute(path: '/cart', builder: (_, _) => const CartPage())]),
          StatefulShellBranch(routes: [GoRoute(path: '/account', builder: (_, _) => const AccountPage())]),
        ],
      ),
      GoRoute(path: '/products', builder: (_, state) => ProductListPage(key: ValueKey(state.uri.toString()), category: state.uri.queryParameters['category'])),
      GoRoute(path: '/search', builder: (_, _) => const ProductListPage(search: true)),
      GoRoute(path: '/showcase', builder: (_, _) => const ShowcasePage()),
      GoRoute(path: '/product/:slug', builder: (_, state) => ProductPage(slug: state.pathParameters['slug']!)),
      GoRoute(path: '/login', builder: (_, state) => LoginPage(from: state.uri.queryParameters['from'])),
      GoRoute(path: '/register', builder: (_, state) => RegisterPage(from: state.uri.queryParameters['from'])),
      GoRoute(path: '/forgot-password', builder: (_, _) => const ForgotPasswordPage()),
      GoRoute(path: '/checkout', builder: (_, _) => const CheckoutPage()),
      GoRoute(
        path: '/orders/:reference',
        builder: (_, state) => OrderPage(
          reference: state.pathParameters['reference']!,
          initial: state.extra is OrderDetail ? state.extra as OrderDetail : null,
          justPlaced: state.uri.queryParameters['new'] == '1',
        ),
      ),
      GoRoute(path: '/account/orders', builder: (_, _) => const OrdersPage()),
      GoRoute(path: '/account/addresses', builder: (_, _) => const AddressesPage()),
      GoRoute(path: '/account/addresses/new', builder: (_, _) => const AddressFormPage()),
      GoRoute(path: '/settings', builder: (_, _) => const SettingsPage()),
    ],
  );
}

class _MainShell extends StatelessWidget {
  const _MainShell({required this.shell});

  final StatefulNavigationShell shell;

  @override
  Widget build(BuildContext context) {
    final count = context.select((CartCubit c) => c.state.cart.itemsCount);
    return Scaffold(
      body: shell,
      bottomNavigationBar: NavigationBar(
        selectedIndex: shell.currentIndex,
        onDestinationSelected: (i) => shell.goBranch(i, initialLocation: i == shell.currentIndex),
        destinations: [
          const NavigationDestination(icon: Icon(Icons.storefront_outlined), selectedIcon: Icon(Icons.storefront), label: 'Boutique'),
          NavigationDestination(
            icon: Bump(value: count, child: Badge(isLabelVisible: count > 0, label: Text('$count'), child: const Icon(Icons.shopping_bag_outlined))),
            selectedIcon: Bump(value: count, child: Badge(isLabelVisible: count > 0, label: Text('$count'), child: const Icon(Icons.shopping_bag))),
            label: 'Panier',
          ),
          const NavigationDestination(icon: Icon(Icons.person_outline), selectedIcon: Icon(Icons.person), label: 'Compte'),
        ],
      ),
    );
  }
}

class _StreamListenable extends ChangeNotifier {
  _StreamListenable(Stream<Object?> stream) {
    _subscription = stream.listen((_) => notifyListeners());
  }

  late final StreamSubscription<Object?> _subscription;

  @override
  void dispose() {
    _subscription.cancel();
    super.dispose();
  }
}
