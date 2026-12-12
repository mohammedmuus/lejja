import 'dart:convert';

import 'package:path/path.dart' as p;
import 'package:sqflite/sqflite.dart';

/// The shop's books on this phone. Every screen reads from here, so the app
/// works without internet. Records made on the phone wait in [queue] until
/// they reach the server; the server's copy then replaces the local one.
class LocalDb {
  LocalDb._(this._db, this.shopId);

  final Database _db;
  final String shopId;

  static Future<LocalDb> open(String shopId) async {
    final safe = shopId.replaceAll(RegExp(r'[^a-zA-Z0-9-]'), '');
    final path = p.join(await getDatabasesPath(), 'lejja_$safe.db');
    final db = await openDatabase(path, version: 1, onCreate: (db, _) async {
      await db.execute('CREATE TABLE records (kind TEXT NOT NULL, id TEXT NOT NULL, data TEXT NOT NULL, at TEXT, PRIMARY KEY (kind, id))');
      await db.execute('CREATE INDEX records_at ON records (kind, at)');
      await db.execute('CREATE TABLE queue (id TEXT PRIMARY KEY, kind TEXT NOT NULL, data TEXT NOT NULL, created TEXT NOT NULL, error TEXT)');
      await db.execute('CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)');
    });
    return LocalDb._(db, shopId);
  }

  Future<void> close() => _db.close();

  static Future<void> forget(String shopId) async {
    final safe = shopId.replaceAll(RegExp(r'[^a-zA-Z0-9-]'), '');
    await deleteDatabase(p.join(await getDatabasesPath(), 'lejja_$safe.db'));
  }

  // Records
  Future<void> put(String kind, Map<String, dynamic> data) async {
    await _db.insert('records', {'kind': kind, 'id': '${data['id']}', 'data': jsonEncode(data), 'at': '${data['at'] ?? data['updated_at'] ?? ''}'},
        conflictAlgorithm: ConflictAlgorithm.replace);
  }

  Future<void> putAll(String kind, List<dynamic> rows) async {
    final batch = _db.batch();
    for (final row in rows) {
      if (row is! Map<String, dynamic>) continue;
      batch.insert('records', {'kind': kind, 'id': '${row['id']}', 'data': jsonEncode(row), 'at': '${row['at'] ?? row['updated_at'] ?? ''}'},
          conflictAlgorithm: ConflictAlgorithm.replace);
    }
    await batch.commit(noResult: true);
  }

  Future<void> replaceAll(String kind, List<dynamic> rows) async {
    await _db.delete('records', where: 'kind = ?', whereArgs: [kind]);
    await putAll(kind, rows);
  }

  Future<void> remove(String kind, String id) => _db.delete('records', where: 'kind = ? AND id = ?', whereArgs: [kind, id]);

  Future<Map<String, dynamic>?> one(String kind, String id) async {
    final rows = await _db.query('records', columns: ['data'], where: 'kind = ? AND id = ?', whereArgs: [kind, id], limit: 1);
    return rows.isEmpty ? null : _decode(rows.first['data']);
  }

  /// All records of a kind, newest first when they carry a time.
  Future<List<Map<String, dynamic>>> all(String kind, {String? since}) async {
    final rows = await _db.query('records',
        columns: ['data'], where: since == null ? 'kind = ?' : 'kind = ? AND at >= ?', whereArgs: since == null ? [kind] : [kind, since], orderBy: 'at DESC');
    return rows.map((r) => _decode(r['data'])).whereType<Map<String, dynamic>>().toList();
  }

  // Waiting records
  Future<void> enqueue(String id, String kind, Map<String, dynamic> data) async {
    await _db.insert('queue', {'id': id, 'kind': kind, 'data': jsonEncode(data), 'created': DateTime.now().toIso8601String()},
        conflictAlgorithm: ConflictAlgorithm.ignore);
  }

  Future<List<Map<String, dynamic>>> waiting({int limit = 200}) async {
    final rows = await _db.query('queue', orderBy: 'created ASC', limit: limit);
    return rows.map((r) => {'id': r['id'], 'kind': r['kind'], 'data': _decode(r['data']) ?? <String, dynamic>{}, 'error': r['error']}).toList();
  }

  Future<int> waitingCount() async => Sqflite.firstIntValue(await _db.rawQuery('SELECT COUNT(*) FROM queue WHERE error IS NULL')) ?? 0;

  Future<void> done(String id) => _db.delete('queue', where: 'id = ?', whereArgs: [id]);

  Future<void> failed(String id, String error) => _db.update('queue', {'error': error}, where: 'id = ?', whereArgs: [id]);

  Future<List<Map<String, dynamic>>> refused() async {
    final rows = await _db.query('queue', where: 'error IS NOT NULL', orderBy: 'created DESC');
    return rows.map((r) => {'id': r['id'], 'kind': r['kind'], 'data': _decode(r['data']) ?? <String, dynamic>{}, 'error': r['error']}).toList();
  }

  // Small values
  Future<String?> meta(String key) async {
    final rows = await _db.query('meta', where: 'key = ?', whereArgs: [key], limit: 1);
    return rows.isEmpty ? null : rows.first['value'] as String?;
  }

  Future<void> setMeta(String key, String value) => _db.insert('meta', {'key': key, 'value': value}, conflictAlgorithm: ConflictAlgorithm.replace);

  Future<Map<String, dynamic>?> metaJson(String key) async => _decode(await meta(key));

  Future<void> setMetaJson(String key, Map<String, dynamic> value) => setMeta(key, jsonEncode(value));

  static Map<String, dynamic>? _decode(Object? raw) {
    if (raw is! String) return null;
    try {
      final data = jsonDecode(raw);
      return data is Map<String, dynamic> ? data : null;
    } catch (_) {
      return null;
    }
  }
}
