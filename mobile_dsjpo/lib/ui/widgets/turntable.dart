import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/scheduler.dart';

import '../../data/models/catalog.dart';
import '../../utils/theme.dart';
import 'product_photo.dart';

/// Photo détourée : fond transparent, jamais recadrée.
///
/// Aperçu d'un coloris non photographié ([ShowcaseView.tint]) : la photo d'un coloris
/// clair passe en niveaux de gris puis prend la couleur, en gardant plis et ombres.
class CutoutImage extends StatelessWidget {
  const CutoutImage({super.key, required this.url, this.tint, this.label = '', this.alignment = Alignment.center});

  CutoutImage.view(ShowcaseView view, {Key? key, String label = '', Alignment alignment = Alignment.center})
      : this(key: key, url: view.front, tint: view.tint, label: label, alignment: alignment);

  final String url;
  final Color? tint;
  final String label;
  final Alignment alignment;

  static const _grey = ColorFilter.matrix([
    0.2126 * 1.06, 0.7152 * 1.06, 0.0722 * 1.06, 0, 0,
    0.2126 * 1.06, 0.7152 * 1.06, 0.0722 * 1.06, 0, 0,
    0.2126 * 1.06, 0.7152 * 1.06, 0.0722 * 1.06, 0, 0,
    0, 0, 0, 1, 0,
  ]);

  @override
  Widget build(BuildContext context) {
    Widget image = Image.network(
      url,
      fit: BoxFit.contain,
      alignment: alignment,
      gaplessPlayback: true,
      errorBuilder: (_, _, _) => ProductPhoto(url: null, label: label),
    );
    final color = tint;
    if (color != null) {
      image = ColorFiltered(colorFilter: ColorFilter.mode(color, BlendMode.modulate), child: ColorFiltered(colorFilter: _grey, child: image));
    }
    return image;
  }
}

/// Plateau tournant : la pièce pivote toute seule ; on la fait tourner du doigt.
///
/// - avec une photo de dos : tour complet ; sans : balancement de trois quarts (jamais de face inversée) ;
/// - changement de coloris : demi-tour rapide, la pièce revient dans la nouvelle couleur ;
/// - un reflet lumineux balaie la pièce, l'ombre et le reflet au sol suivent la rotation.
class Turntable extends StatefulWidget {
  const Turntable({super.key, required this.view, this.label = ''});

  final ShowcaseView view;
  final String label;

  @override
  State<Turntable> createState() => TurntableState();
}

@visibleForTesting
class TurntableState extends State<Turntable> with TickerProviderStateMixin {
  static const _limit = 70 * math.pi / 180;
  static const _swing = 32 * math.pi / 180;
  static const _speed = 32 * math.pi / 180; // par seconde

  late final Ticker _ticker = createTicker(_tick);
  late final AnimationController _flip = AnimationController(vsync: this, duration: const Duration(milliseconds: 460))
    ..addListener(_onFlip)
    ..addStatusListener((s) {
      if (s == AnimationStatus.completed) _flip.value = 0;
    });
  late ShowcaseView _shown = widget.view;
  ShowcaseView? _next;
  double angle = 0;
  double _osc = 0;
  bool _dragging = false;
  bool _still = false;
  Duration _last = Duration.zero;

  /// Vue affichée (l'ancienne pendant la première moitié du demi-tour).
  ShowcaseView get shownView => _shown;

  bool get showsBack => _shown.canTurnAround && math.cos(_displayAngle) < 0;

  double get _flipOffset {
    if (!_flip.isAnimating) return 0;
    final t = Curves.easeInOut.transform(_flip.value);
    return t < 0.5 ? t * math.pi : (t - 1) * math.pi;
  }

  double get _displayAngle => angle + _flipOffset;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _still = MediaQuery.of(context).disableAnimations;
    if (!_ticker.isActive) _ticker.start();
  }

  @override
  void didUpdateWidget(Turntable oldWidget) {
    super.didUpdateWidget(oldWidget);
    final v = widget.view;
    final same = v.front == _shown.front && v.tint == _shown.tint && v.back == _shown.back;
    if (same && _next == null) return;
    if (_still) {
      _apply(v);
    } else {
      _next = v;
      _flip.forward(from: 0);
    }
  }

  void _onFlip() {
    final next = _next;
    if (next != null && _flip.value >= 0.5) {
      _next = null;
      _apply(next);
    }
  }

  void _apply(ShowcaseView v) {
    setState(() {
      _shown = v;
      if (!v.canTurnAround) angle = math.atan2(math.sin(angle), math.cos(angle)).clamp(-_limit, _limit);
    });
  }

  @override
  void dispose() {
    _ticker.dispose();
    _flip.dispose();
    super.dispose();
  }

  void _tick(Duration elapsed) {
    final dt = ((elapsed - _last).inMicroseconds / 1e6).clamp(0.0, 0.05);
    _last = elapsed;
    if (_still && !_flip.isAnimating) return;
    setState(() {
      if (_dragging || _still) return;
      if (_shown.canTurnAround) {
        angle += _speed * dt;
      } else {
        _osc += dt;
        angle += (_swing * math.sin(_osc * 0.9) - angle) * math.min(1, dt * 2.5);
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final shown = _displayAngle;
    final back = showsBack;
    final facing = math.cos(shown).abs();
    final view = _shown;
    final url = back ? view.back! : view.front;
    final piece = CutoutImage(key: ValueKey('$url${view.tint}'), url: url, tint: view.tint, label: widget.label, alignment: Alignment.bottomCenter);
    // Reflet lumineux : une bande claire qui traverse la pièce selon l'angle.
    final sheenAt = math.sin(shown) * 1.4;
    final lit = ShaderMask(
      blendMode: BlendMode.srcATop,
      shaderCallback: (rect) => LinearGradient(
        begin: Alignment(-1 + sheenAt, -0.3),
        end: Alignment(1 + sheenAt, 0.3),
        colors: [Colors.white.withValues(alpha: 0), Colors.white.withValues(alpha: 0.22), Colors.white.withValues(alpha: 0)],
        stops: const [0.3, 0.5, 0.7],
      ).createShader(rect),
      child: piece,
    );
    Matrix4 turn(double a) => Matrix4.identity()
      ..setEntry(3, 2, 0.0012)
      ..rotateY(a);
    return GestureDetector(
      behavior: HitTestBehavior.opaque,
      onHorizontalDragStart: (_) => _dragging = true,
      onHorizontalDragUpdate: (d) => setState(() {
        angle += d.delta.dx * 0.012;
        if (!_shown.canTurnAround) angle = angle.clamp(-_limit, _limit);
      }),
      onHorizontalDragEnd: (_) {
        _dragging = false;
        _osc = math.asin((angle / _swing).clamp(-1.0, 1.0)) / 0.9;
      },
      child: LayoutBuilder(
        builder: (context, constraints) {
          final h = constraints.maxHeight;
          final pieceHeight = h * 0.80;
          return Stack(
            fit: StackFit.expand,
            children: [
              // Reflet au sol, très discret.
              Positioned(
                left: 32,
                right: 32,
                top: pieceHeight,
                height: pieceHeight * 0.5,
                child: IgnorePointer(
                  child: ShaderMask(
                    blendMode: BlendMode.dstIn,
                    shaderCallback: (rect) => const LinearGradient(
                      begin: Alignment.topCenter,
                      end: Alignment.bottomCenter,
                      colors: [Color(0x1F000000), Color(0x00000000)],
                    ).createShader(rect),
                    child: OverflowBox(
                      alignment: Alignment.topCenter,
                      maxHeight: pieceHeight,
                      child: Transform(
                        alignment: Alignment.topCenter,
                        transform: Matrix4.diagonal3Values(1, -1, 1)..multiply(turn(back ? shown + math.pi : shown)),
                        child: SizedBox(height: pieceHeight, child: piece),
                      ),
                    ),
                  ),
                ),
              ),
              // Ombre au sol : s'affine quand la pièce est de profil.
              Positioned(
                bottom: h - pieceHeight - 10,
                left: constraints.maxWidth * (0.375 - 0.15 * facing),
                right: constraints.maxWidth * (0.375 - 0.15 * facing),
                height: 20,
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(100),
                    gradient: RadialGradient(colors: [AppColors.navy.withValues(alpha: 0.24), AppColors.navy.withValues(alpha: 0)]),
                  ),
                ),
              ),
              Positioned(
                left: 32,
                right: 32,
                top: 0,
                height: pieceHeight,
                child: Transform(alignment: Alignment.center, transform: turn(back ? shown + math.pi : shown), child: lit),
              ),
              if (view.isPreview)
                const Positioned(top: 8, left: 0, right: 0, child: Center(child: _PreviewChip())),
            ],
          );
        },
      ),
    );
  }
}

class _PreviewChip extends StatelessWidget {
  const _PreviewChip();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return DecoratedBox(
      decoration: BoxDecoration(color: Colors.white.withValues(alpha: 0.88), borderRadius: BorderRadius.circular(999)),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 5),
        child: Text('APERÇU DU COLORIS', style: theme.textTheme.labelSmall?.copyWith(color: const Color(0xFF667089), fontWeight: FontWeight.w700, letterSpacing: 1)),
      ),
    );
  }
}
