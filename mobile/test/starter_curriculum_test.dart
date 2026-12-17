import 'package:flutter_test/flutter_test.dart';

import 'package:saarthi/core/starter_curriculum.dart';

void main() {
  test('StarterCurriculum contains 15 verified tasks across 3 confidence tiers', () {
    expect(StarterCurriculum.items.length, 15);
    expect(StarterCurriculum.items.map((e) => e.id).toSet().length, 15);
    expect(
      StarterCurriculum.items.map((e) => e.tier).toSet(),
      {
        CurriculumTier.everydayBasics,
        CurriculumTier.familyMedia,
        CurriculumTier.stayingSafe,
      },
    );
  });
}
