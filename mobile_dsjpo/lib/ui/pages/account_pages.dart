import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../../core/api/api_exception.dart';
import '../../cubits/auth/auth_cubit.dart';
import '../../cubits/preferences/preferences_cubit.dart';
import '../../data/models/shipping.dart';
import '../../data/repositories/shipping_repository.dart';
import '../widgets/brand_wordmark.dart';
import '../widgets/legal_links.dart';
import '../widgets/states.dart';

class AccountPage extends StatelessWidget {
  const AccountPage({super.key});

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthCubit>().state;
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Compte')),
      body: ListView(
        padding: const EdgeInsets.symmetric(vertical: 8),
        children: [
          if (!auth.isAuthenticated)
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 24, 20, 24),
              child: Column(children: [
                const BrandWordmark(),
                const SizedBox(height: 20),
                Text('Connectez-vous pour suivre vos commandes et gérer vos adresses.', textAlign: TextAlign.center, style: theme.textTheme.bodyLarge),
                const SizedBox(height: 20),
                SizedBox(width: double.infinity, child: FilledButton(onPressed: () => context.push('/login?from=/account'), child: const Text('Se connecter'))),
                const SizedBox(height: 10),
                SizedBox(width: double.infinity, child: OutlinedButton(onPressed: () => context.push('/register?from=/account'), child: const Text('Créer un compte'))),
              ]),
            )
          else ...[
            ListTile(
              contentPadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 8),
              leading: CircleAvatar(
                radius: 26,
                backgroundColor: theme.colorScheme.primary,
                foregroundColor: theme.colorScheme.onPrimary,
                child: Text(_initials(auth.user?.fullName ?? auth.user?.email ?? '?'), style: const TextStyle(fontWeight: FontWeight.w700)),
              ),
              title: Text(auth.user?.fullName.isNotEmpty ?? false ? auth.user!.fullName : 'Mon compte', style: const TextStyle(fontWeight: FontWeight.w600)),
              subtitle: Text(auth.user?.email ?? ''),
            ),
            const Divider(),
            _Item(icon: Icons.receipt_long_outlined, label: 'Mes commandes', onTap: () => context.push('/account/orders')),
            _Item(icon: Icons.location_on_outlined, label: 'Mes adresses', onTap: () => context.push('/account/addresses')),
          ],
          _Item(icon: Icons.tune, label: 'Réglages', onTap: () => context.push('/settings')),
          _Item(icon: Icons.description_outlined, label: 'Conditions générales de vente', onTap: () => openSitePage('/cgv/')),
          _Item(icon: Icons.privacy_tip_outlined, label: 'Confidentialité', onTap: () => openSitePage('/confidentialite/')),
          if (auth.isAuthenticated) ...[
            const Divider(),
            _Item(
              icon: Icons.logout,
              label: 'Se déconnecter',
              onTap: () async {
                await context.read<AuthCubit>().logout();
                if (context.mounted) showMessage(context, 'Vous êtes déconnecté(e).');
              },
            ),
            ListTile(
              contentPadding: const EdgeInsets.symmetric(horizontal: 20),
              leading: Icon(Icons.delete_outline, color: theme.colorScheme.error),
              title: Text('Supprimer mon compte', style: TextStyle(color: theme.colorScheme.error)),
              onTap: () => showDialog<void>(context: context, builder: (_) => BlocProvider.value(value: context.read<AuthCubit>(), child: const _DeleteAccountDialog())),
            ),
          ],
          const SizedBox(height: 32),
          Center(child: Text('DSJPO — De rien, je suis partie, j’ai osé.', style: theme.textTheme.bodySmall?.copyWith(fontStyle: FontStyle.italic, color: theme.colorScheme.onSurfaceVariant))),
        ],
      ),
    );
  }

  static String _initials(String name) {
    final parts = name.trim().split(RegExp(r'\s+')).where((p) => p.isNotEmpty).toList();
    if (parts.isEmpty) return '?';
    return parts.take(2).map((p) => p[0].toUpperCase()).join();
  }
}

class _Item extends StatelessWidget {
  const _Item({required this.icon, required this.label, required this.onTap});

  final IconData icon;
  final String label;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => ListTile(
        contentPadding: const EdgeInsets.symmetric(horizontal: 20),
        leading: Icon(icon),
        title: Text(label),
        trailing: const Icon(Icons.chevron_right),
        onTap: onTap,
      );
}

class AddressesPage extends StatefulWidget {
  const AddressesPage({super.key});

  @override
  State<AddressesPage> createState() => _AddressesPageState();
}

class _AddressesPageState extends State<AddressesPage> {
  List<Address>? _addresses;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final addresses = await context.read<ShippingRepository>().addresses();
      if (mounted) setState(() => _addresses = addresses);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    }
  }

  Future<void> _delete(Address address) async {
    try {
      await context.read<ShippingRepository>().deleteAddress(address.id);
      await _load();
    } on ApiException catch (error) {
      if (mounted) showMessage(context, error.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final addresses = _addresses;
    return Scaffold(
      appBar: AppBar(title: const Text('Mes adresses')),
      floatingActionButton: FloatingActionButton.extended(
        icon: const Icon(Icons.add),
        label: const Text('Ajouter'),
        onPressed: () async {
          final added = await context.push<Address>('/account/addresses/new');
          if (added != null) _load();
        },
      ),
      body: _error != null
          ? ErrorView(message: _error!, onRetry: _load)
          : addresses == null
              ? const LoadingView()
              : addresses.isEmpty
                  ? const MessageView(icon: Icons.location_off_outlined, title: 'Aucune adresse', message: 'Ajoutez une adresse pour être livré(e) chez vous.')
                  : ListView.separated(
                      padding: const EdgeInsets.fromLTRB(20, 12, 20, 96),
                      itemCount: addresses.length,
                      separatorBuilder: (_, _) => const SizedBox(height: 12),
                      itemBuilder: (_, i) {
                        final a = addresses[i];
                        return Card(
                          child: ListTile(
                            contentPadding: const EdgeInsets.fromLTRB(16, 8, 8, 8),
                            title: Text(a.label.isNotEmpty ? '${a.label} — ${a.fullName}' : a.fullName, style: const TextStyle(fontWeight: FontWeight.w600)),
                            subtitle: Text('${a.summary}\n${a.phone}${a.isDefault ? '\nAdresse par défaut' : ''}'),
                            isThreeLine: true,
                            trailing: IconButton(tooltip: 'Supprimer', icon: const Icon(Icons.delete_outline), onPressed: () => _delete(a)),
                          ),
                        );
                      },
                    ),
    );
  }
}

class SettingsPage extends StatelessWidget {
  const SettingsPage({super.key});

  @override
  Widget build(BuildContext context) {
    final prefs = context.watch<PreferencesCubit>();
    final theme = Theme.of(context);
    Widget title(String text) => Padding(
          padding: const EdgeInsets.only(bottom: 12),
          child: Text(text, style: theme.textTheme.titleSmall?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
        );
    return Scaffold(
      appBar: AppBar(title: const Text('Réglages')),
      body: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          title('Afficher les prix en'),
          SegmentedButton<String>(
            segments: const [
              ButtonSegment(value: 'CDF', label: Text('Francs congolais')),
              ButtonSegment(value: 'USD', label: Text('Dollars')),
            ],
            selected: {prefs.state.currency},
            onSelectionChanged: (s) => prefs.setCurrency(s.first),
          ),
          const SizedBox(height: 8),
          Text('La conversion est faite par DSJPO avec le taux du jour.', style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
          const SizedBox(height: 32),
          title('Apparence'),
          SegmentedButton<ThemeMode>(
            segments: const [
              ButtonSegment(value: ThemeMode.system, label: Text('Système'), icon: Icon(Icons.brightness_auto_outlined)),
              ButtonSegment(value: ThemeMode.light, label: Text('Clair'), icon: Icon(Icons.light_mode_outlined)),
              ButtonSegment(value: ThemeMode.dark, label: Text('Sombre'), icon: Icon(Icons.dark_mode_outlined)),
            ],
            selected: {prefs.state.themeMode},
            onSelectionChanged: (s) => prefs.setThemeMode(s.first),
          ),
        ],
      ),
    );
  }
}


class _DeleteAccountDialog extends StatefulWidget {
  const _DeleteAccountDialog();

  @override
  State<_DeleteAccountDialog> createState() => _DeleteAccountDialogState();
}

class _DeleteAccountDialogState extends State<_DeleteAccountDialog> {
  final _password = TextEditingController();
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _password.dispose();
    super.dispose();
  }

  Future<void> _delete() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await context.read<AuthCubit>().deleteAccount(_password.text);
      if (!mounted) return;
      Navigator.of(context).pop();
      showMessage(context, 'Votre compte a été supprimé. Merci d’avoir fait confiance à DSJPO.');
    } on ApiException catch (error) {
      setState(() => _error = error.fieldError('password') ?? error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return AlertDialog(
      title: const Text('Supprimer mon compte ?'),
      content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
        const Text('Vos informations personnelles, adresses et panier seront supprimés. Les commandes passées sont conservées de façon anonyme pour la comptabilité.'),
        const SizedBox(height: 16),
        TextField(
          controller: _password,
          obscureText: true,
          decoration: InputDecoration(labelText: 'Confirmez avec votre mot de passe', errorText: _error, errorMaxLines: 3),
        ),
      ]),
      actions: [
        TextButton(onPressed: _busy ? null : () => Navigator.of(context).pop(), child: const Text('Annuler')),
        TextButton(
          onPressed: _busy ? null : _delete,
          style: TextButton.styleFrom(foregroundColor: theme.colorScheme.error),
          child: Text(_busy ? 'Suppression…' : 'Supprimer définitivement'),
        ),
      ],
    );
  }
}
