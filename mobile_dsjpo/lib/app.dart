import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'core/api/api_client.dart';
import 'core/config.dart';
import 'core/storage/token_storage.dart';
import 'cubits/auth/auth_cubit.dart';
import 'cubits/cart/cart_cubit.dart';
import 'cubits/catalog/shop_cubit.dart';
import 'cubits/preferences/preferences_cubit.dart';
import 'data/repositories/auth_repository.dart';
import 'data/repositories/cart_repository.dart';
import 'data/repositories/catalog_repository.dart';
import 'data/repositories/order_repository.dart';
import 'data/repositories/shipping_repository.dart';
import 'router.dart';
import 'utils/theme.dart';

/// Tout ce dont l'application a besoin pour parler à l'API.
class AppDependencies {
  AppDependencies({required this.preferences, required this.api})
      : auth = AuthRepository(api),
        catalog = CatalogRepository(api),
        cart = CartRepository(api),
        shipping = ShippingRepository(api),
        orders = OrderRepository(api);

  factory AppDependencies.create(SharedPreferences preferences) => AppDependencies(
        preferences: preferences,
        api: ApiClient(baseUrl: AppConfig.apiBaseUrl, tokens: SecureTokenStorage()),
      );

  final SharedPreferences preferences;
  final ApiClient api;
  final AuthRepository auth;
  final CatalogRepository catalog;
  final CartRepository cart;
  final ShippingRepository shipping;
  final OrderRepository orders;
}

class DsjpoApp extends StatefulWidget {
  const DsjpoApp({super.key, required this.dependencies});

  final AppDependencies dependencies;

  @override
  State<DsjpoApp> createState() => _DsjpoAppState();
}

class _DsjpoAppState extends State<DsjpoApp> {
  late final PreferencesCubit _preferences;
  late final AuthCubit _auth;
  late final CartCubit _cart;
  late final ShopCubit _shop;
  late final GoRouter _router;

  @override
  void initState() {
    super.initState();
    final deps = widget.dependencies;
    _preferences = PreferencesCubit(deps.preferences);
    _auth = AuthCubit(deps.auth);
    _cart = CartCubit(deps.cart);
    _shop = ShopCubit(deps.catalog);
    deps.api
      ..currency = (() => _preferences.state.currency)
      ..onSessionExpired = _auth.sessionExpired;
    _router = buildRouter(auth: _auth, preferences: _preferences);
    _auth.restore();
    _shop.load();
  }

  @override
  void dispose() {
    _router.dispose();
    for (final cubit in [_preferences, _auth, _cart, _shop]) {
      cubit.close();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final deps = widget.dependencies;
    return MultiRepositoryProvider(
      providers: [
        RepositoryProvider.value(value: deps.auth),
        RepositoryProvider.value(value: deps.catalog),
        RepositoryProvider.value(value: deps.cart),
        RepositoryProvider.value(value: deps.shipping),
        RepositoryProvider.value(value: deps.orders),
      ],
      child: MultiBlocProvider(
        providers: [
          BlocProvider.value(value: _preferences),
          BlocProvider.value(value: _auth),
          BlocProvider.value(value: _cart),
          BlocProvider.value(value: _shop),
        ],
        child: MultiBlocListener(
          listeners: [
            // Le panier suit la session : chargé à la connexion, vidé à la déconnexion.
            BlocListener<AuthCubit, AuthState>(
              listenWhen: (a, b) => a.status != b.status,
              listener: (_, state) => state.isAuthenticated ? _cart.load() : _cart.reset(),
            ),
            // Changement de monnaie : le serveur recalcule les montants du panier.
            BlocListener<PreferencesCubit, PreferencesState>(
              listenWhen: (a, b) => a.currency != b.currency,
              listener: (_, _) {
                if (_auth.state.isAuthenticated) _cart.load();
              },
            ),
          ],
          child: BlocBuilder<PreferencesCubit, PreferencesState>(
            buildWhen: (a, b) => a.themeMode != b.themeMode,
            builder: (_, prefs) => MaterialApp.router(
              debugShowCheckedModeBanner: false,
              title: 'DSJPO',
              theme: AppTheme.light,
              darkTheme: AppTheme.dark,
              themeMode: prefs.themeMode,
              locale: const Locale('fr'),
              supportedLocales: const [Locale('fr')],
              localizationsDelegates: GlobalMaterialLocalizations.delegates,
              routerConfig: _router,
            ),
          ),
        ),
      ),
    );
  }
}
