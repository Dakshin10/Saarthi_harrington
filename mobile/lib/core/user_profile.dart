import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// The person using the phone, asked once at onboarding. Kept on the phone; the name is also
/// what the family sees when they pair.
@immutable
class UserProfile {
  const UserProfile({this.name, this.age});

  final String? name;
  final int? age;

  static const int minAge = 1;
  static const int maxAge = 120;

  bool get isComplete => (name?.isNotEmpty ?? false) && age != null;
}

/// Loads and saves [UserProfile] in SharedPreferences.
class UserProfileStore {
  UserProfileStore._();

  static const String _nameKey = 'user_profile_name';
  static const String _ageKey = 'user_profile_age';

  static final ValueNotifier<UserProfile> current = ValueNotifier(const UserProfile());

  static Future<UserProfile> load() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final name = prefs.getString(_nameKey)?.trim();
      final profile = UserProfile(
        name: (name == null || name.isEmpty) ? null : name,
        age: prefs.getInt(_ageKey),
      );
      current.value = profile;
      return profile;
    } catch (e) {
      debugPrint('UserProfileStore.load failed: $e');
      return current.value;
    }
  }

  static Future<void> save(UserProfile profile) async {
    current.value = profile;
    try {
      final prefs = await SharedPreferences.getInstance();
      final name = profile.name?.trim();
      if (name == null || name.isEmpty) {
        await prefs.remove(_nameKey);
      } else {
        await prefs.setString(_nameKey, name);
      }
      final age = profile.age;
      if (age == null) {
        await prefs.remove(_ageKey);
      } else {
        await prefs.setInt(_ageKey, age);
      }
    } catch (e) {
      debugPrint('UserProfileStore.save failed: $e');
    }
  }

  /// Typed age text as a number; null when empty, not a number, or outside minAge..maxAge.
  static int? parseAge(String text) {
    final n = int.tryParse(text.trim());
    if (n == null || n < UserProfile.minAge || n > UserProfile.maxAge) return null;
    return n;
  }

  /// The name to show the family: hers if saved, else [fallback].
  static String nameOr(String fallback) => current.value.name ?? fallback;
}
