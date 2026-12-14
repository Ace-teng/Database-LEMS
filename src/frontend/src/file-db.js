// Isolate parsing from the UI. Import only the LEMS projections, never SQL scripts.
import initSqlJs from 'sql.js'
import wasm from 'sql.js/dist/sql-wasm-browser.wasm?url'
import schema from '../../../database/mysql/01_schema.sql?raw'

function exportSnapshot(db, s) {
  db.run('PRAGMA foreign_keys=ON; BEGIN;')
  db.run(schema.replaceAll(' AUTO_INCREMENT', ' AUTOINCREMENT'))
  db.run(
    'CREATE TABLE samples(device_id VARCHAR(32) REFERENCES devices(device_id), t BIGINT NOT NULL, temp DOUBLE NOT NULL,hum DOUBLE NOT NULL,PRIMARY KEY(device_id,t))',
  )
  db.run("INSERT INTO users VALUES (1,'管理员','admin'), (2,'教师','teacher')")
  db.run("INSERT INTO metrics VALUES(1,'temperature','温度','°C'),(2,'humidity','湿度','%')")
  const labIds = new Map(),
    rules = new Map(),
    last = new Map()
  s.labs.forEach((l, i) => {
    db.run('INSERT INTO labs VALUES(?,?,?,?)', [i + 1, l.id, l.name, l.building])
    labIds.set(l.id, i + 1)
    db.run('INSERT INTO user_labs VALUES(1,?)', [i + 1])
  })
  db.run('INSERT INTO user_labs VALUES(2,1)')
  for (const p of s.points) last.set(p.device, Math.max(p.t, last.get(p.device) || 0))
  s.devices.forEach((d, i) => {
    db.run('INSERT INTO devices VALUES(?,?,?,?)', [d.id, labIds.get(d.lab), d.name, +d.enabled])
    for (const m of [1, 2])
      db.run('INSERT INTO monitoring_tasks VALUES(?,?,?,60,1,?)', [
        i * 2 + m,
        d.id,
        m,
        last.get(d.id) ?? null,
      ])
    db.run('INSERT INTO alarm_rules VALUES(?,?,?,1)', [i + 1, i * 2 + 1, d.limit])
    rules.set(d.id, i + 1)
  })
  for (const e of s.events) {
    db.run('INSERT INTO alarm_events VALUES(?,?,?,?,?,?,?,?,?,?,?)', [
      e.id,
      rules.get(e.device),
      e.t,
      e.value,
      e.limit,
      e.recovered,
      e.confirmed ? 1 : null,
      e.confirmed,
      e.closed ? 1 : null,
      e.closed,
      e.note,
    ])
  }
  const stmt = db.prepare('INSERT INTO samples VALUES(?,?,?,?)')
  for (const p of s.points) stmt.run([p.device, p.t, p.temp, p.hum])
  stmt.free()
  db.run('COMMIT')
  return db.export()
}
function readSnapshot(db) {
  db.run('PRAGMA trusted_schema=OFF;PRAGMA query_only=ON')
  const query = (sql) => {
    const res = db.exec(sql)[0]
    return res
      ? res.values.map((row) => Object.fromEntries(res.columns.map((col, i) => [col, row[i]])))
      : []
  }
  const require = (pass, message) => {
    if (!pass) throw Error(message)
  }
  require(!query(
    "SELECT name FROM sqlite_master WHERE type IN ('view','trigger') OR sql LIKE 'CREATE VIRTUAL%'",
  ).length, '请使用不含视图或触发器的模板库')
  require(!query('PRAGMA foreign_key_check').length, '请先修复外键引用')
  const labs = query(
    'SELECT lab_code AS id,lab_name AS name,building FROM labs ORDER BY lab_id LIMIT 101',
  )
  const devices =
    query(`SELECT device_id AS id,device_name AS name,lab_code AS lab,d.enabled,upper_limit AS "limit" FROM devices d
    JOIN labs USING(lab_id) JOIN monitoring_tasks t USING(device_id)
    JOIN metrics USING(metric_id) JOIN alarm_rules r USING(task_id)
    WHERE metric_code='temperature' AND r.enabled=1 ORDER BY device_id LIMIT 201`)
  const events =
    query(`SELECT event_id AS id,t.device_id AS device,triggered_at AS t,measured_value AS value,
    threshold_at_event AS "limit", recovered_at AS recovered,confirmed_at AS confirmed,closed_at AS closed,
    handling_note AS note,c.username AS confirmedBy,b.username AS closedBy FROM alarm_events
    JOIN alarm_rules USING(rule_id) JOIN monitoring_tasks t USING(task_id)
    LEFT JOIN users c ON c.user_id=confirmed_by LEFT JOIN users b ON b.user_id=closed_by LIMIT 2001`)
  const points = query('SELECT device_id AS device,t,temp,hum FROM samples ORDER BY t LIMIT 20001')
  require(labs.length > 0 &&
    labs.length <= 100 &&
    devices.length <= 200 &&
    points.length <= 20000 &&
    events.length <= 2000, '模板最多支持 100 个实验室、200 个测点、2 万采样、2000 条事件')
  require(devices.length ===
    query('SELECT COUNT(*) AS total FROM devices')[0]
      .total, '每台设备都需关联温度任务和一条已启用的上限规则')
  const time = (t) => Number.isSafeInteger(t) && t > 0 && t < 4102444800000
  const bound = (v, a, b) => Number.isFinite(v) && v >= a && v <= b
  const codes = new Set(devices.map((d) => d.id))
  for (const l of labs)
    require([l.id, l.name, l.building].every(
      (v) => typeof v === 'string' && v.length <= 60,
    ), '实验室字段格式不符')
  for (const d of devices) {
    require(/^[A-Za-z][A-Za-z0-9_]{0,31}$/.test(d.id) &&
      typeof d.name === 'string' &&
      bound(d.limit, -50, 120) &&
      labs.some((l) => l.id === d.lab), '设备编号、实验室或上限不合法')
    d.enabled = !!d.enabled
  }
  for (const p of points)
    require(codes.has(p.device) &&
      time(p.t) &&
      bound(p.temp, -50, 120) &&
      bound(p.hum, 0, 100), '请检查采样时间戳、温湿度和设备编号')
  for (const e of events)
    require(codes.has(e.device) &&
      Number.isSafeInteger(e.id) &&
      time(e.t) &&
      [e.recovered, e.confirmed, e.closed].every((v) => v === null || time(v)) &&
      Number.isFinite(e.value) &&
      Number.isFinite(e.limit) &&
      typeof e.note === 'string', '请检查事件字段')
  return { labs, devices, points, events }
}
self.onmessage = async ({ data }) => {
  let db
  try {
    const SQL = await initSqlJs({ locateFile: () => new URL(wasm, self.location.href).href })
    db = new SQL.Database(data.bytes)
    self.postMessage({ result: data.bytes ? readSnapshot(db) : exportSnapshot(db, data.state) })
  } catch (err) {
    self.postMessage({ error: err.message })
  } finally {
    db?.close()
  }
}
