import 'package:flutter/material.dart';

import 'design_tokens.dart';

enum StepMark { done, current, pending }

typedef ChecklistStep = ({String label, StepMark mark});

/// What Saarthi is doing, one line per step: a green tick when done, an orange ring for the step
/// in progress, a pale ring for what is still to come.
class StepChecklist extends StatelessWidget {
  const StepChecklist({super.key, required this.steps});

  final List<ChecklistStep> steps;

  static const double _mark = 26;

  @override
  Widget build(BuildContext context) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (var i = 0; i < steps.length; i++) ...[
            if (i > 0) const _Joint(),
            _row(context, steps[i]),
          ],
        ],
      );

  Widget _row(BuildContext context, ChecklistStep step) {
    final p = SaarthiPalette.of(context);
    return Row(
      children: [
        AnimatedSwitcher(
          duration: SaarthiMotion.reduced(context) ? Duration.zero : SaarthiMotion.base,
          child: StepMarkIcon(key: ValueKey(step.mark), mark: step.mark, size: _mark),
        ),
        const SizedBox(width: SaarthiSpace.lg),
        Expanded(
          child: Text(
            step.label,
            style: TextStyle(
              fontSize: SaarthiType.body,
              height: 1.3,
              color: step.mark == StepMark.pending ? p.inkMuted : p.ink,
            ),
          ),
        ),
      ],
    );
  }
}

class _Joint extends StatelessWidget {
  const _Joint();

  @override
  Widget build(BuildContext context) => Align(
        alignment: Alignment.centerLeft,
        child: Container(
          width: 2,
          height: SaarthiSpace.md,
          margin: const EdgeInsets.symmetric(horizontal: StepChecklist._mark / 2 - 1, vertical: 2),
          color: SaarthiPalette.of(context).outline.withValues(alpha: 0.3),
        ),
      );
}

class StepMarkIcon extends StatelessWidget {
  const StepMarkIcon({super.key, required this.mark, this.size = 26});

  final StepMark mark;
  final double size;

  @override
  Widget build(BuildContext context) {
    final p = SaarthiPalette.of(context);
    if (mark == StepMark.done) {
      return Container(
        width: size,
        height: size,
        decoration: BoxDecoration(shape: BoxShape.circle, color: p.success),
        child: Icon(Icons.check_rounded, size: size * 0.7, color: p.surface),
      );
    }
    final current = mark == StepMark.current;
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        border: Border.all(
          color: current ? p.primary : p.outline.withValues(alpha: 0.45),
          width: current ? 3 : 2.5,
        ),
      ),
    );
  }
}
