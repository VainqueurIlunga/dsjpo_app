import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../../core/api/api_exception.dart';
import '../../cubits/auth/auth_cubit.dart';
import '../../data/repositories/auth_repository.dart';
import '../widgets/brand_wordmark.dart';
import '../widgets/legal_links.dart';

/// Retourne là où le client était avant de se connecter.
void _leave(BuildContext context, String? from) {
  if (from != null && from.startsWith('/')) {
    context.go(from);
  } else if (context.canPop()) {
    context.pop();
  } else {
    context.go('/shop');
  }
}

class LoginPage extends StatefulWidget {
  const LoginPage({super.key, this.from});

  final String? from;

  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  final _form = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _loading = false;
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      await context.read<AuthCubit>().login(_email.text, _password.text);
      if (mounted) _leave(context, widget.from);
    } on ApiException catch (error) {
      setState(() => _error = error.isUnauthorized ? 'E-mail ou mot de passe incorrect.' : error.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return _AuthScaffold(
      title: 'Bon retour',
      subtitle: 'Connectez-vous pour retrouver votre panier et vos commandes.',
      child: Form(
        key: _form,
        child: AutofillGroup(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              TextFormField(
                controller: _email,
                keyboardType: TextInputType.emailAddress,
                autofillHints: const [AutofillHints.email],
                textInputAction: TextInputAction.next,
                decoration: const InputDecoration(labelText: 'Adresse e-mail'),
                validator: (v) => (v == null || !v.contains('@')) ? 'Adresse e-mail invalide.' : null,
              ),
              const SizedBox(height: 16),
              _PasswordField(controller: _password, onSubmitted: _submit),
              if (_error != null) ...[
                const SizedBox(height: 16),
                Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
              ],
              Align(
                alignment: Alignment.centerRight,
                child: TextButton(onPressed: () => context.push('/forgot-password'), child: const Text('Mot de passe oublié ?')),
              ),
              const SizedBox(height: 12),
              FilledButton(onPressed: _loading ? null : _submit, child: _loading ? const _Spinner() : const Text('Se connecter')),
              const SizedBox(height: 12),
              TextButton(
                onPressed: () => context.pushReplacement('/register${widget.from != null ? '?from=${Uri.encodeComponent(widget.from!)}' : ''}'),
                child: const Text('Pas encore de compte ? Créer un compte'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class RegisterPage extends StatefulWidget {
  const RegisterPage({super.key, this.from});

  final String? from;

  @override
  State<RegisterPage> createState() => _RegisterPageState();
}

class _RegisterPageState extends State<RegisterPage> {
  final _form = GlobalKey<FormState>();
  final _firstName = TextEditingController();
  final _lastName = TextEditingController();
  final _email = TextEditingController();
  final _phone = TextEditingController(text: '+243');
  final _password = TextEditingController();
  bool _loading = false;
  ApiException? _error;

  @override
  void dispose() {
    for (final c in [_firstName, _lastName, _email, _phone, _password]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final phone = _phone.text.trim() == '+243' ? '' : _phone.text;
      await context.read<AuthCubit>().register(email: _email.text, password: _password.text, firstName: _firstName.text, lastName: _lastName.text, phone: phone);
      if (mounted) _leave(context, widget.from);
    } on ApiException catch (error) {
      setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  String? _required(String? v) => (v == null || v.trim().isEmpty) ? 'Champ obligatoire.' : null;

  @override
  Widget build(BuildContext context) {
    final error = _error;
    final general = error != null && error.fieldErrors.isEmpty ? error.message : null;
    return _AuthScaffold(
      title: 'Créer un compte',
      subtitle: 'Rejoignez DSJPO et osez votre style.',
      child: Form(
        key: _form,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(
                  child: TextFormField(
                    controller: _firstName,
                    textCapitalization: TextCapitalization.words,
                    autofillHints: const [AutofillHints.givenName],
                    decoration: InputDecoration(labelText: 'Prénom', errorText: error?.fieldError('first_name')),
                    validator: _required,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: TextFormField(
                    controller: _lastName,
                    textCapitalization: TextCapitalization.words,
                    autofillHints: const [AutofillHints.familyName],
                    decoration: InputDecoration(labelText: 'Nom', errorText: error?.fieldError('last_name')),
                    validator: _required,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            TextFormField(
              controller: _email,
              keyboardType: TextInputType.emailAddress,
              autofillHints: const [AutofillHints.email],
              decoration: InputDecoration(labelText: 'Adresse e-mail', errorText: error?.fieldError('email')),
              validator: (v) => (v == null || !v.contains('@')) ? 'Adresse e-mail invalide.' : null,
            ),
            const SizedBox(height: 16),
            TextFormField(
              controller: _phone,
              keyboardType: TextInputType.phone,
              autofillHints: const [AutofillHints.telephoneNumber],
              decoration: InputDecoration(labelText: 'Téléphone (facultatif)', helperText: 'Format international, ex. +243812345678', errorText: error?.fieldError('phone')),
            ),
            const SizedBox(height: 16),
            _PasswordField(controller: _password, errorText: error?.fieldError('password'), helper: 'Au moins 8 caractères, pas uniquement des chiffres.', onSubmitted: _submit),
            if (general != null) ...[
              const SizedBox(height: 16),
              Text(general, style: TextStyle(color: Theme.of(context).colorScheme.error)),
            ],
            const SizedBox(height: 20),
            const TermsConsent(),
            const SizedBox(height: 20),
            FilledButton(onPressed: _loading ? null : _submit, child: _loading ? const _Spinner() : const Text('Créer mon compte')),
            const SizedBox(height: 12),
            TextButton(
              onPressed: () => context.pushReplacement('/login${widget.from != null ? '?from=${Uri.encodeComponent(widget.from!)}' : ''}'),
              child: const Text('Déjà client ? Se connecter'),
            ),
          ],
        ),
      ),
    );
  }
}

class _AuthScaffold extends StatelessWidget {
  const _AuthScaffold({required this.title, required this.subtitle, required this.child});

  final String title;
  final String subtitle;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(24, 0, 24, 32),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Center(child: BrandWordmark()),
                  const SizedBox(height: 32),
                  Text(title, style: theme.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700)),
                  const SizedBox(height: 6),
                  Text(subtitle, style: theme.textTheme.bodyMedium?.copyWith(color: theme.colorScheme.onSurfaceVariant)),
                  const SizedBox(height: 28),
                  child,
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _PasswordField extends StatefulWidget {
  const _PasswordField({required this.controller, this.errorText, this.helper, this.onSubmitted});

  final TextEditingController controller;
  final String? errorText;
  final String? helper;
  final VoidCallback? onSubmitted;

  @override
  State<_PasswordField> createState() => _PasswordFieldState();
}

class _PasswordFieldState extends State<_PasswordField> {
  bool _hidden = true;

  @override
  Widget build(BuildContext context) => TextFormField(
        controller: widget.controller,
        obscureText: _hidden,
        autofillHints: const [AutofillHints.password],
        onFieldSubmitted: (_) => widget.onSubmitted?.call(),
        decoration: InputDecoration(
          labelText: 'Mot de passe',
          helperText: widget.helper,
          helperMaxLines: 2,
          errorText: widget.errorText,
          errorMaxLines: 4,
          suffixIcon: IconButton(
            tooltip: _hidden ? 'Afficher' : 'Masquer',
            icon: Icon(_hidden ? Icons.visibility_outlined : Icons.visibility_off_outlined),
            onPressed: () => setState(() => _hidden = !_hidden),
          ),
        ),
        validator: (v) => (v == null || v.isEmpty) ? 'Champ obligatoire.' : null,
      );
}

class _Spinner extends StatelessWidget {
  const _Spinner();

  @override
  Widget build(BuildContext context) => const SizedBox(height: 20, width: 20, child: CircularProgressIndicator(strokeWidth: 2));
}


class ForgotPasswordPage extends StatefulWidget {
  const ForgotPasswordPage({super.key});

  @override
  State<ForgotPasswordPage> createState() => _ForgotPasswordPageState();
}

class _ForgotPasswordPageState extends State<ForgotPasswordPage> {
  final _form = GlobalKey<FormState>();
  final _email = TextEditingController();
  bool _loading = false;
  String? _sent;
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final message = await context.read<AuthRepository>().requestPasswordReset(_email.text);
      setState(() => _sent = message);
    } on ApiException catch (error) {
      setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return _AuthScaffold(
      title: 'Mot de passe oublié',
      subtitle: 'Indiquez l’adresse e-mail de votre compte : nous vous envoyons un lien pour choisir un nouveau mot de passe.',
      child: _sent != null
          ? Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Row(children: [
                Icon(Icons.mark_email_read_outlined, color: theme.colorScheme.primary),
                const SizedBox(width: 12),
                Expanded(child: Text(_sent!, style: theme.textTheme.bodyLarge)),
              ]),
              const SizedBox(height: 8),
              Text('Pensez à regarder dans les courriers indésirables.', style: theme.textTheme.bodySmall),
              const SizedBox(height: 24),
              OutlinedButton(onPressed: () => context.pop(), child: const Text('Retour à la connexion')),
            ])
          : Form(
              key: _form,
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                TextFormField(
                  controller: _email,
                  keyboardType: TextInputType.emailAddress,
                  autofillHints: const [AutofillHints.email],
                  decoration: const InputDecoration(labelText: 'Adresse e-mail'),
                  validator: (v) => (v == null || !v.contains('@')) ? 'Adresse e-mail invalide.' : null,
                  onFieldSubmitted: (_) => _submit(),
                ),
                if (_error != null) ...[
                  const SizedBox(height: 12),
                  Text(_error!, style: TextStyle(color: theme.colorScheme.error)),
                ],
                const SizedBox(height: 24),
                FilledButton(onPressed: _loading ? null : _submit, child: _loading ? const _Spinner() : const Text('Recevoir le lien')),
              ]),
            ),
    );
  }
}
