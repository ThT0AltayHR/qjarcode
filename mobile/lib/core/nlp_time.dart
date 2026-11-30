/// Tiny Turkish/English natural-language time parser for scheduled tasks.
/// "yarın 12:00'de testleri çalıştır", "2 saat sonra", "cuma akşam 8",
/// "tomorrow at 9am", "in 30 minutes", "her gün 09:00".
class ParsedWhen {
  final DateTime? at;
  final String? repeat;
  const ParsedWhen(this.at, this.repeat);
}

const _trDays = {
  'pazartesi': 1, 'salı': 2, 'sali': 2, 'çarşamba': 3, 'carsamba': 3, 'perşembe': 4, 'persembe': 4,
  'cuma': 5, 'cumartesi': 6, 'pazar': 7,
};
const _enDays = {
  'monday': 1, 'tuesday': 2, 'wednesday': 3, 'thursday': 4, 'friday': 5, 'saturday': 6, 'sunday': 7,
};

ParsedWhen parseWhen(String input, {DateTime? now}) {
  final n = now ?? DateTime.now();
  final s = ' ${input.toLowerCase().replaceAll('’', "'")} ';
  String? repeat;
  if (RegExp(r'her ?gün|daily|every ?day').hasMatch(s)) repeat = 'daily';
  if (RegExp(r'her ?hafta|weekly|every ?week').hasMatch(s)) repeat = 'weekly';

  // relative offsets
  final rel = RegExp(r'(\d+)\s*(dakika|dk|saat|gün|minutes?|mins?|hours?|hrs?|days?)\s*(sonra)?').firstMatch(s);
  final inRel = RegExp(r'\bin\s+(\d+)\s*(minutes?|mins?|hours?|hrs?|days?)').firstMatch(s);
  final m = inRel ?? (rel != null && (rel.group(3) != null) ? rel : null);
  if (m != null) {
    final v = int.parse(m.group(1)!);
    final u = m.group(2)!;
    Duration d;
    if (u.startsWith('dak') || u == 'dk' || u.startsWith('min')) {
      d = Duration(minutes: v);
    } else if (u.startsWith('saat') || u.startsWith('h')) {
      d = Duration(hours: v);
    } else {
      d = Duration(days: v);
    }
    return ParsedWhen(n.add(d), repeat);
  }

  DateTime day = DateTime(n.year, n.month, n.day);
  bool dayGiven = false;
  if (RegExp(r'öbür ?gün|yarından sonra|day after tomorrow').hasMatch(s)) {
    day = day.add(const Duration(days: 2));
    dayGiven = true;
  } else if (RegExp(r'yarın|yarin|tomorrow').hasMatch(s)) {
    day = day.add(const Duration(days: 1));
    dayGiven = true;
  } else if (RegExp(r'bugün|bugun|today|tonight|bu akşam').hasMatch(s)) {
    dayGiven = true;
  } else {
    for (final e in {..._trDays, ..._enDays}.entries) {
      if (RegExp('(^|[^a-zçğıöşü])${e.key}([^a-zçğıöşü]|\$)').hasMatch(s)) {
        // "cumartesi" contains "cuma": match the longest name first
        if (e.key == 'cuma' && s.contains('cumartesi')) continue;
        if (e.key == 'pazar' && s.contains('pazartesi')) continue;
        var diff = (e.value - n.weekday) % 7;
        if (diff == 0) diff = 7;
        day = day.add(Duration(days: diff));
        dayGiven = true;
        break;
      }
    }
  }

  int? hour;
  int minute = 0;
  final hm = RegExp(r'(\d{1,2})[:.](\d{2})').firstMatch(s);
  if (hm != null) {
    hour = int.parse(hm.group(1)!);
    minute = int.parse(hm.group(2)!);
  } else {
    final ap = RegExp(r'(\d{1,2})\s*(am|pm)').firstMatch(s);
    final saat = RegExp(r'(?:saat|at)\s*(\d{1,2})').firstMatch(s);
    final mood = RegExp(r'(sabah|öğleden sonra|akşam|aksam|gece)\s*(\d{1,2})').firstMatch(s);
    if (ap != null) {
      hour = int.parse(ap.group(1)!) % 12 + (ap.group(2) == 'pm' ? 12 : 0);
    } else if (mood != null) {
      hour = int.parse(mood.group(2)!);
      final w = mood.group(1)!;
      if ((w.startsWith('ak') || w.startsWith('öğ') || w == 'gece') && hour < 12) hour += 12;
      if (w == 'gece' && hour == 24) hour = 0;
    } else if (saat != null) {
      hour = int.parse(saat.group(1)!);
    } else if (s.contains('öğlen') || s.contains('noon')) {
      hour = 12;
    } else if (s.contains('sabah') || s.contains('morning')) {
      hour = 9;
    } else if (s.contains('akşam') || s.contains('evening') || s.contains('tonight')) {
      hour = 20;
    }
  }
  if (hour == null && !dayGiven) return ParsedWhen(null, repeat);
  hour ??= 9;
  if (hour > 23 || minute > 59) return ParsedWhen(null, repeat);
  var at = DateTime(day.year, day.month, day.day, hour, minute);
  if (!dayGiven && at.isBefore(n)) at = at.add(const Duration(days: 1));
  return ParsedWhen(at, repeat);
}
