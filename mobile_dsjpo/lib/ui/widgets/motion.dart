import 'package:flutter/material.dart';

/// Mouvements de l'application : courts, doux, jamais gratuits.
///
/// Une seule courbe et trois durées pour que tout bouge de la même façon.
/// Si le téléphone demande de réduire les animations, tout s'affiche directement.
abstract final class Motion {
  static const fast = Duration(milliseconds: 180);
  static const medium = Duration(milliseconds: 280);
  static const slow = Duration(milliseconds: 420);
  static const curve = Curves.easeOutCubic;

  static bool reduced(BuildContext context) => MediaQuery.maybeDisableAnimationsOf(context) ?? false;
}

/// Apparition : fondu et légère montée (12 px). Ne se rejoue pas quand l'élément
/// revient à l'écran en faisant défiler (une liste qui « clignote » fatigue l'œil).
class FadeSlideIn extends StatefulWidget {
  const FadeSlideIn({super.key, required this.child, this.delay = Duration.zero, this.id});

  final Widget child;
  final Duration delay;

  /// Identifiant de l'élément : une fois apparu, il ne s'anime plus.
  final Object? id;

  static final _seen = <Object>{};

  @override
  State<FadeSlideIn> createState() => _FadeSlideInState();
}

class _FadeSlideInState extends State<FadeSlideIn> with SingleTickerProviderStateMixin {
  // Le délai fait partie de l'animation (pas de minuterie qui survivrait à l'écran).
  late final AnimationController _controller = AnimationController(vsync: this, duration: Motion.slow + widget.delay);
  late final Animation<double> _curve = CurvedAnimation(
    parent: _controller,
    curve: Interval(widget.delay.inMicroseconds / (Motion.slow + widget.delay).inMicroseconds, 1, curve: Motion.curve),
  );
  bool _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_started) return;
    _started = true;
    final id = widget.id;
    final already = id != null && FadeSlideIn._seen.contains(id);
    if (Motion.reduced(context) || already) {
      _controller.value = 1;
      return;
    }
    if (id != null) {
      if (FadeSlideIn._seen.length > 400) FadeSlideIn._seen.clear();
      FadeSlideIn._seen.add(id);
    }
    _controller.forward();
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _curve,
      builder: (context, child) => Opacity(
        opacity: _curve.value,
        child: Transform.translate(offset: Offset(0, 12 * (1 - _curve.value)), child: child),
      ),
      child: widget.child,
    );
  }
}

/// Retour au toucher : l'élément s'enfonce très légèrement (3 %).
///
/// Écoute le doigt sans entrer en concurrence avec les autres gestes : fonctionne
/// autour d'un InkWell, et se relâche dès que le doigt fait défiler la page.
class Pressable extends StatefulWidget {
  const Pressable({super.key, required this.child, this.onTap, this.scale = 0.97});

  final Widget child;

  /// Facultatif : laisser null si l'enfant gère déjà le toucher (InkWell, bouton).
  final VoidCallback? onTap;
  final double scale;

  @override
  State<Pressable> createState() => _PressableState();
}

class _PressableState extends State<Pressable> {
  bool _down = false;
  Offset _origin = Offset.zero;

  void _set(bool value) {
    if (_down != value && mounted && !Motion.reduced(context)) setState(() => _down = value);
  }

  @override
  Widget build(BuildContext context) {
    Widget child = AnimatedScale(scale: _down ? widget.scale : 1, duration: Motion.fast, curve: Motion.curve, child: widget.child);
    if (widget.onTap != null) {
      child = GestureDetector(behavior: HitTestBehavior.opaque, onTap: widget.onTap, child: child);
    }
    return Listener(
      onPointerDown: (e) {
        _origin = e.position;
        _set(true);
      },
      onPointerMove: (e) {
        if ((e.position - _origin).distance > 12) _set(false);
      },
      onPointerUp: (_) => _set(false),
      onPointerCancel: (_) => _set(false),
      child: child,
    );
  }
}

/// Petit rebond quand une valeur change (ex. nombre d'articles du panier).
class Bump extends StatelessWidget {
  const Bump({super.key, required this.value, required this.child});

  final Object value;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    if (Motion.reduced(context)) return child;
    return TweenAnimationBuilder<double>(
      key: ValueKey(value),
      tween: Tween(begin: 1.25, end: 1),
      duration: Motion.slow,
      curve: Curves.easeOutBack,
      builder: (_, scale, child) => Transform.scale(scale: scale, child: child),
      child: child,
    );
  }
}

/// Fondu enchaîné quand un texte ou un état change (prix, libellé de bouton).
class SoftSwitch extends StatelessWidget {
  const SoftSwitch({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) => AnimatedSwitcher(
        duration: Motion.reduced(context) ? Duration.zero : Motion.fast,
        switchInCurve: Motion.curve,
        switchOutCurve: Curves.easeIn,
        transitionBuilder: (child, animation) => FadeTransition(opacity: animation, child: child),
        layoutBuilder: (current, previous) => Stack(alignment: Alignment.centerLeft, children: [...previous, ?current]),
        child: child,
      );
}

/// Transition entre pages : fondu et montée de quelques pixels, la page quittée s'efface à peine.
class SoftPageTransitionsBuilder extends PageTransitionsBuilder {
  const SoftPageTransitionsBuilder();

  @override
  Duration get transitionDuration => Motion.medium;

  @override
  Widget buildTransitions<T>(PageRoute<T> route, BuildContext context, Animation<double> animation, Animation<double> secondaryAnimation, Widget child) {
    if (Motion.reduced(context)) return child;
    final enter = CurvedAnimation(parent: animation, curve: Motion.curve, reverseCurve: Curves.easeInCubic);
    final leave = CurvedAnimation(parent: secondaryAnimation, curve: Motion.curve);
    return FadeTransition(
      opacity: Tween<double>(begin: 1, end: 0.85).animate(leave),
      child: FadeTransition(
        opacity: enter,
        child: SlideTransition(
          position: Tween(begin: const Offset(0, 0.025), end: Offset.zero).animate(enter),
          child: child,
        ),
      ),
    );
  }
}
