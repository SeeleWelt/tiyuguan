import { renderer, camera, sub } from './renderer.js'
import { profile, form } from './physics.js'
const $ = (id) => document.getElementById(id),
  all = (s) => Array.from(document.querySelectorAll(s)),
  click = (id, fn) => ($(id).onclick = fn)
const icons = {
  list: 'M3 6h18M3 12h18M3 18h18',
  layers: 'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
  ruler: 'M2 15l13-13 7 7-13 13zM6 11l3 3M10 7l2 2M14 3l3 3',
  box: 'M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10',
  movie: 'M3 5h18v14H3zM3 9h18M7 5l2 4M14 5l2 4M10 12l4 2-4 2z',
  save: 'M12 2v13m-5-5 5 5 5-5M3 15v6h18v-6',
  expand: 'M3 9V3h6m6 0h6v6m0 6v6h-6M9 21H3v-6',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6',
  fold: 'M6 9l6-6 6 6m0 6-6 6-6-6',
  isolate: 'M2 12Q12-3 22 12 12 27 2 12zm13 0a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  home: 'M2 11l10-9 10 9M5 9v12h5v-7h4v7h5V9',
  map: 'M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2zM9 3v16m6-14v16',
  focus: 'M3 8V3h5m8 0h5v5m0 8v5h-5m-8 0H3v-5m13-4a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
  play: 'M6 3l15 9-15 9z',
}
all('[data-icon]').forEach((el) =>
  el.insertAdjacentHTML(
    'afterbegin',
    `<svg viewBox="0 0 24 24"><path d="${icons[el.dataset.icon]}"/></svg>`,
  ),
)
const canvas = $('view'),
  start = [12, 9, 10, -28, 39, 454],
  state = {
    cam: start.slice(),
    limit: 2800000,
    selected: 0,
    solo: false,
    semantic: false,
  }
const palette = new Float32Array(144 * 3),
  groups = new Map(),
  byId = new Map()
let meta,
  shots,
  engine,
  tab = 'objects',
  drawBox = false,
  pending = 0,
  delay,
  toast,
  loading = false
const cacheKey = 'stadium-v1',
  saved = JSON.parse(localStorage.getItem(cacheKey) || '{}')
let { scale = null, edits = {}, keys = [] } = saved
function save() {
  localStorage.setItem(cacheKey, JSON.stringify({ scale, edits, keys }))
}
function note(text) {
  $('notice').hidden = false
  $('notice').textContent = text
  clearTimeout(toast)
  toast = setTimeout(() => ($('notice').hidden = true), 2500)
}
const fmt = (n) => n.toLocaleString('zh-CN'),
  unit = () => (scale ? 'm' : '模型单位'),
  length = (n) => (n * (scale || 1)).toFixed(2),
  selected = () => byId.get(state.selected)
function download(name, value, type = 'application/json') {
  const el = document.createElement('a')
  el.href = URL.createObjectURL(new Blob([value], { type }))
  el.download = name
  el.click()
  setTimeout(() => URL.revokeObjectURL(el.href), 1500)
}
function render(fast = false) {
  if (!engine) return
  if (pending) cancelAnimationFrame(pending)
  pending = requestAnimationFrame(() => {
    pending = 0
    const limit = fast ? 900000 : state.limit
    engine.draw({ ...state, limit })
    overlay()
    $('status').textContent = `${fmt(Math.min(limit, engine.total))} 点预览`
  })
  clearTimeout(delay)
  if (fast) delay = setTimeout(() => render(), 170)
}
function resize() {
  const d = Math.min(devicePixelRatio, 1.65, 2200 / canvas.clientWidth)
  canvas.width = Math.round(canvas.clientWidth * d)
  canvas.height = Math.round(canvas.clientHeight * d)
  render()
}
new ResizeObserver(resize).observe(canvas)
function tree() {
  const q = $('query').value.trim().toLowerCase(),
    open = all('details[open]').map((e) => e.dataset.group)
  let total = 0
  $('tree').innerHTML =
    Array.from(groups, ([g, objects]) => {
      const list = objects.filter((o) =>
        [g, o.name, o.id].join(' ').toLowerCase().includes(q),
      )
      total += list.length
      return list.length
        ? `<details data-group="${g}" ${q || open.includes(g) || (!open.length && g === '主体育场') ? 'open' : ''}><summary>${g}<small>${list.length}</small></summary>${list.map((o) => `<button data-id="${o.id}" class="${state.selected === o.id ? 'on' : ''}"><i style="background:${o.color}"></i>${o.name}<small>${o.id}</small></button>`).join('')}</details>`
        : ''
    }).join('') || '<p>没有匹配的对象</p>'
  $('num').textContent = total
}
$('query').oninput = tree
click('fold', () => {
  const open = !all('#tree details[open]').length
  all('#tree details').forEach((e) => (e.open = open))
})
click('menu', () => document.body.classList.toggle('opened'))
$('tree').onclick = (e) => {
  const b = e.target.closest('[data-id]')
  if (b) {
    if (tab === 'film' || tab === 'measure') switchTab('objects')
    select(+b.dataset.id)
    focusObject()
  }
}
function sync() {
  for (const [id, value] of Object.entries({
    real: !state.semantic,
    semantic: state.semantic,
    box: drawBox,
    solo: state.solo,
  }))
    $(id).classList.toggle('on', value)
  for (const id of ['solo', 'focus']) $(id).disabled = !state.selected
  $('unit').textContent = scale ? '人工校准 · m' : '模型单位 · 未校准'
  $('tour').hidden = tab !== 'objects' || !!state.selected
  $('measure').hidden = tab !== 'measure'
  $('film').hidden = tab !== 'film'
  $('details').hidden = !(
    tab === 'physics' ||
    (tab === 'objects' && state.selected)
  )
  all('[data-tab]').forEach((b) =>
    b.classList.toggle('on', b.dataset.tab === tab),
  )
}
function select(id) {
  state.selected = id
  if (!id) state.solo = false
  document.body.classList.remove('opened')
  all('[data-id].on').forEach((e) => e.classList.remove('on'))
  if (id) {
    let b = document.querySelector(`[data-id="${id}"]`)
    if (!b) {
      $('query').value = ''
      tree()
      b = document.querySelector(`[data-id="${id}"]`)
    }
    b.parentElement.open = true
    b.classList.add('on')
    b.scrollIntoView({ block: 'nearest' })
  }
  details()
  sync()
  render()
}
function details() {
  const el = $('details'),
    o = selected()
  el.scrollTop = 0
  if (o?.group === '复核') {
    el.innerHTML =
      '<strong>边缘与未决点</strong><p>这些点缺乏可靠边界，暂不提供物理档案。</p><button id=returnScene>取消选择</button>'
    click('returnScene', () => select(0))
    return
  }
  if (!o) {
    el.innerHTML =
      '<strong>物理档案</strong><p>点击场景中的物体或从目录选择对象，查看和修改材料及接触参数。</p>'
    return
  }
  const dims = sub(o.hi, o.lo),
    phys = tab === 'physics'
  el.innerHTML = `<div class="row"><strong>${o.name}</strong><span class="grow"></span><button id="dismiss" class="close">×</button></div><p>${o.group}　·　${fmt(o.count)} 点</p><small>场景轴向包围盒 X × Z × Y　·　${unit()}</small><div class="value">${[dims[0], dims[2], dims[1]].map(length).join(' × ')}</div><small>高斯中心 0.5% 至 99.5% 分位范围</small><div class="row"><button id="go">聚焦</button><button id="isolate">${state.solo ? '退出隔离' : '隔离'}</button><button id="props">${phys ? '分割' : '物理档案'}</button></div>${phys ? form(o, scale, edits[o.id] || {}) : ''}`
  click('dismiss', () => {
    if (phys) switchTab('objects')
    select(0)
  })
  click('props', () => switchTab(phys ? 'objects' : 'physics'))
  click('go', focusObject)
  click('isolate', isolate)
  if (phys)
    click('restore', () => {
      delete edits[o.id]
      save()
      details()
    })
}
$('details').onchange = (e) => {
  const field = e.target.dataset.field
  if (!field) return
  const o = selected(),
    obj = (edits[o.id] ??= {}),
    value = e.target.value
  if (
    !e.target.checkValidity() ||
    (field === 'poisson' && value !== '' && (+value <= -1 || +value >= 0.5))
  ) {
    note('数值超出可用范围')
    details()
    return
  }
  if (value === '') delete obj[field]
  else obj[field] = e.target.tagName === 'SELECT' ? value : +value
  const scroll = $('details').scrollTop
  save()
  details()
  $('details').scrollTop = scroll
}
function focusObject() {
  const o = selected()
  if (!o) return
  stop()
  const dims = sub(o.hi, o.lo)
  state.cam = [
    ...o.lo.map((v, i) => v + dims[i] / 2),
    state.cam[3],
    Math.max(28, state.cam[4] > 80 ? 62 : state.cam[4]),
    Math.max(12, Math.hypot(...dims) * 1.7),
  ]
  render()
}
function isolate() {
  if (!state.selected) return
  state.solo = !state.solo
  if (state.solo) focusObject()
  details()
  sync()
  render()
}
click('solo', isolate)
click('focus', focusObject)
click('box', () => {
  drawBox = !drawBox
  if (!selected()) note('选中对象后显示尺寸框')
  sync()
  render()
})
for (const id of ['real', 'semantic'])
  click(id, () => {
    state.semantic = id === 'semantic'
    sync()
    render()
  })
function home(cam) {
  stop()
  state.cam = cam
  select(0)
}
click('home', () => home(start.slice()))
click('top', () =>
  home([
    33,
    1,
    0,
    0,
    89.9,
    Math.max(855, (1220 * canvas.height) / canvas.width),
  ]),
)
click('aerial', () =>
  home([
    20,
    5,
    0,
    -9,
    53,
    Math.max(882, (1350 * canvas.height) / canvas.width),
  ]),
)
function switchTab(t) {
  stop()
  tab = t
  if (t === 'measure' || t === 'film') select(0)
  if (t === 'film') {
    state.semantic = false
    $('timeline').value = 0
  }
  if (t === 'physics' && !selected()) select(3)
  details()
  sync()
  render()
}
all('[data-tab]').forEach((b) => (b.onclick = () => switchTab(b.dataset.tab)))
function clean() {
  document.body.classList.toggle('clean')
  resize()
}
click('clean', clean)
click('export', () => document.querySelector('dialog').showModal())
const profiles = () =>
  meta.objects
    .filter((o) => o.group !== '复核')
    .map((o) => profile(o, scale, edits[o.id]))
click('json', () =>
  download(
    '体育馆-对象档案.json',
    JSON.stringify(
      {
        sha256: meta.sha256,
        scale,
        profiles: profiles(),
        measurement: { mode, points },
      },
      null,
      2,
    ),
  ),
)
click('csv', () => {
  const rows = profiles(),
    fields = Object.keys(rows[0])
  download(
    '体育馆-对象档案.csv',
    String.fromCharCode(65279) +
      [
        fields.join(','),
        ...rows.map((o) =>
          fields
            .map((k) => '"' + String(o[k] ?? '').replaceAll('"', '""') + '"')
            .join(','),
        ),
      ].join(String.fromCharCode(10)),
    'text/csv',
  )
})
let points = [],
  done = false,
  mode = 'line'
const distance = (a, b) => Math.hypot(...sub(a, b))
function area() {
  return (
    Math.abs(
      points.reduce((s, p, i) => {
        const q = points[(i + 1) % points.length]
        return s + p[0] * q[2] - p[2] * q[0]
      }, 0),
    ) / 2
  )
}
function measure() {
  const n = points.length,
    valid = n >= (mode === 'area' ? 3 : 2),
    line = mode === 'line' || mode === 'scale'
  const sum = points.slice(1).reduce((s, p, i) => s + distance(p, points[i]), 0)
  const text =
    mode === 'area'
      ? `水平面积　${(area() * (scale || 1) ** 2).toFixed(2)} ${unit()}²`
      : `${line ? '距离' : '折线长'}　${length(sum)} ${unit()}`
  $('result').textContent = valid
    ? text
    : n
      ? '请继续选点'
      : '点击模型表面选择起点'
  $('finish').disabled = !valid || done
  $('undo').disabled = !n
  $('clear').disabled = !n
  $('scaleForm').hidden = mode !== 'scale' || !valid
  $('resetScale').hidden = !scale
  all('[data-mode]').forEach((b) =>
    b.classList.toggle('on', b.dataset.mode === mode),
  )
  overlay()
}
function reset() {
  points = []
  done = false
  measure()
}
all('[data-mode]').forEach(
  (b) =>
    (b.onclick = () => {
      mode = b.dataset.mode
      reset()
    }),
)
click('clear', reset)
click('undo', () => {
  points.pop()
  done = false
  measure()
})
click('finish', () => {
  done = true
  measure()
  note('已完成，再次点选开始新测量')
})
$('scaleForm').onsubmit = (e) => {
  e.preventDefault()
  const d = distance(...points)
  if (d < 0.001) return note('请选两个不同的点')
  scale = +e.target.querySelector('input').value / d
  save()
  sync()
  measure()
  note('已按实长校准全场')
}
click('resetScale', () => {
  scale = null
  save()
  sync()
  measure()
})
function overlay() {
  const svg = $('overlay'),
    w = canvas.clientWidth,
    h = canvas.clientHeight,
    { project } = camera(state.cam, w, h)
  let html = ''
  const xy = (p) => p.slice(0, 2).join(',')
  const label = (p, s) =>
    `<text x="${p[0]}" y="${p[1] - 8}" fill="white" stroke="#162126" stroke-width="4" paint-order="stroke" font-size="13" text-anchor="middle">${s}</text>`
  if (tab === 'measure') {
    const v = points.map(project)
    if (v.every((p) => p[2] > 0.15)) {
      const shape = mode === 'area' ? 'polygon' : 'polyline'
      if (v.length > 1)
        html += `<${shape} points="${v.map(xy).join(' ')}" fill="${mode === 'area' ? '#ff853640' : 'none'}" stroke="#ffa057" stroke-width="3"/>`
      v.forEach((p, i) => {
        html += `<circle cx="${p[0]}" cy="${p[1]}" r="5" fill="#ff6925" stroke="white" stroke-width="2"/>`
        if (i)
          html += label(
            p.map((x, k) => (x + v[i - 1][k]) / 2),
            length(distance(points[i], points[i - 1])) + ' ' + unit(),
          )
      })
    }
  } else if (drawBox && selected()) {
    const { lo, hi } = selected(),
      p = Array.from({ length: 8 }, (_, i) =>
        project(lo.map((x, k) => (i & (1 << k) ? hi[k] : x))),
      )
    if (p.every((q) => q[2] > 0.15))
      p.forEach((a, i) => {
        for (let k = 0; k < 3; k++)
          if (!(i & (1 << k))) {
            const b = p[i | (1 << k)]
            html += `<path d="M${xy(a)} L${xy(b)}" stroke="#ffb067" fill="none" stroke-width="1.6"/>`
            if (!i)
              html += label(
                a.map((x, j) => (x + b[j]) / 2),
                length(hi[k] - lo[k]) + ' ' + unit(),
              )
          }
      })
  }
  svg.innerHTML = html
}
let drag,
  gesture = new Map(),
  pinch = 0
canvas.oncontextmenu = (e) => e.preventDefault()
canvas.onpointerdown = (e) => {
  if (document.body.classList.contains('clean')) {
    clean()
    return
  }
  stop()
  canvas.setPointerCapture(e.pointerId)
  gesture.set(e.pointerId, [e.clientX, e.clientY])
  drag = {
    x: e.clientX,
    y: e.clientY,
    cam: state.cam.slice(),
    pan: e.button !== 0 || e.shiftKey,
    moved: gesture.size > 1,
  }
  if (gesture.size === 2) pinch = distance(...gesture.values())
}
canvas.onpointermove = (e) => {
  if (!drag || !gesture.has(e.pointerId)) return
  gesture.set(e.pointerId, [e.clientX, e.clientY])
  let dx = e.clientX - drag.x,
    dy = e.clientY - drag.y
  const c = drag.cam
  if (gesture.size === 2) {
    state.cam[5] = clamp(
      (c[5] * pinch) / Math.max(1, distance(...gesture.values())),
      3,
      2200,
    )
    render(true)
    return
  }
  if (Math.hypot(dx, dy) < 4 && !drag.moved) return
  drag.moved = true
  if (drag.pan) {
    const { right, down, f } = camera(
      c,
      canvas.clientWidth,
      canvas.clientHeight,
    )
    state.cam = c.map((x, i) =>
      i > 2 ? x : x - ((right[i] * dx + down[i] * dy) * c[5]) / f,
    )
  } else {
    state.cam[3] = c[3] - dx * 0.24
    state.cam[4] = clamp(c[4] + dy * 0.23, 3, 89.95)
  }
  render(true)
}
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v))
canvas.onpointercancel = (e) => {
  gesture.delete(e.pointerId)
  drag = null
}
canvas.onpointerup = (e) => {
  gesture.delete(e.pointerId)
  if (!drag) return
  const pick = !drag.moved && !drag.pan
  drag = null
  if (!pick) {
    render()
    return
  }
  const rect = canvas.getBoundingClientRect(),
    x = Math.floor(((e.clientX - rect.left) * canvas.width) / rect.width),
    y =
      canvas.height -
      1 -
      Math.floor(((e.clientY - rect.top) * canvas.height) / rect.height)
  const hit = engine.draw(state, [x, y])
  if (tab === 'film') return
  if (tab === 'measure') {
    if (!hit) return note('没有选中表面')
    if (done) reset()
    points.push(hit.point)
    done = points.length === 2 && ['line', 'scale'].includes(mode)
    measure()
    return
  }
  select(hit?.id || 0)
}
canvas.ondblclick = () => {
  if (selected()) focusObject()
}
canvas.onwheel = (e) => {
  e.preventDefault()
  stop()
  state.cam[5] = clamp(state.cam[5] * Math.exp(e.deltaY * 0.0014), 3, 2200)
  render(true)
}
let shot = 0,
  playing = false,
  raf = 0
function track() {
  return shot === -1 ? keys : shots[shot].keys
}
function interpolate(t) {
  const path = track()
  if (!path.length) return
  t = 0.45 * t + 0.55 * t * t * (3 - 2 * t)
  if (shot >= 0) {
    const [a, b, c] = path
    return a.map(
      (v, i) => (1 - t) ** 2 * v + 2 * t * (1 - t) * b[i] + t * t * c[i],
    )
  }
  const p = t * (path.length - 1),
    i = Math.floor(p),
    a = path[i],
    b = path[i + 1] || a
  return a.map((v, k) => v + (b[k] - v) * (p - i))
}
function preview(t) {
  const cam = interpolate(t)
  if (cam) {
    state.cam = cam
    render(playing)
  }
}
function stop() {
  if (playing) {
    playing = false
    cancelAnimationFrame(raf)
    $('play').textContent = '播放'
    render()
  }
}
function run() {
  if (playing) return stop()
  if (track().length < 2) return note('请至少保存两个机位')
  playing = true
  $('play').textContent = '暂停'
  const time = clamp(+$('seconds').value || 8, 1, 180) * 1000,
    begin =
      performance.now() -
      ($('timeline').value >= 1000 ? 0 : +$('timeline').value / 1000) * time
  function frame(now) {
    if (!playing) return
    const t = clamp((now - begin) / time, 0, 1)
    $('timeline').value = t * 1000
    preview(t)
    if (t === 1) stop()
    else raf = requestAnimationFrame(frame)
  }
  raf = requestAnimationFrame(frame)
}
function shotUI() {
  all('[data-shot]').forEach((b) =>
    b.classList.toggle('on', shot === +b.dataset.shot),
  )
  $('custom').classList.toggle('on', shot === -1)
  $('custom').textContent = `自定义 (${keys.length})`
  $('drop').disabled = !keys.length
  $('custom').disabled = !keys.length
  $('shotTip').textContent = '按 H 隐藏界面 · 空格播放或暂停 · Esc 返回'
}
function choose(i) {
  stop()
  shot = i
  $('timeline').value = 0
  if (i >= 0) $('seconds').value = shots[i].seconds
  shotUI()
  preview(0)
}
click('example', () => {
  switchTab('film')
  choose(0)
  run()
})
click('play', run)
click('custom', () => choose(-1))
click('addKey', () => {
  stop()
  if (keys.length && keys.at(-1).every((v, i) => v === state.cam[i]))
    return note('请先移动镜头再保存下一个机位')
  keys.push([...state.cam])
  shot = -1
  $('timeline').value = 1000
  save()
  shotUI()
  note('机位已保存')
})
click('drop', () => {
  stop()
  keys.pop()
  save()
  if (!keys.length && shot === -1) choose(0)
  shotUI()
})
$('timeline').oninput = (e) => {
  stop()
  preview(+e.target.value / 1000)
}
click('saveShot', () =>
  track().length < 2
    ? note('请至少保存两个机位')
    : download(
        '体育馆-运镜.json',
        JSON.stringify(
          {
            keys: track(),
            seconds: clamp(+$('seconds').value || 8, 1, 180),
            interpolation: shot < 0 ? 'linear' : 'quadratic',
          },
          null,
          2,
        ),
      ),
)
click('loadShot', () => $('shotFile').click())
$('shotFile').onchange = async (e) => {
  try {
    const obj = JSON.parse(await e.target.files[0].text())
    if (
      !Array.isArray(obj.keys) ||
      obj.keys.length < 2 ||
      obj.keys.length > 500 ||
      obj.keys.some(
        (k) =>
          !Array.isArray(k) ||
          k.length !== 6 ||
          k.some((v) => !Number.isFinite(v)) ||
          k[5] < 1,
      )
    )
      throw Error()
    keys = obj.keys
    if (obj.interpolation === 'quadratic' && keys.length === 3) {
      const [a, b, c] = keys
      keys = Array.from({ length: 51 }, (_, j) => {
        let t = j / 50
        return a.map(
          (v, i) => (1 - t) ** 2 * v + 2 * t * (1 - t) * b[i] + t * t * c[i],
        )
      })
    }
    save()
    $('seconds').value = clamp(+obj.seconds || 8, 1, 180)
    choose(-1)
  } catch {
    note('轨迹格式不正确')
  }
  e.target.value = ''
}
click('capture', () => {
  const pic = document.createElement('canvas')
  pic.width = canvas.width
  pic.height = canvas.height
  const ctx = pic.getContext('2d')
  ctx.fillStyle = '#121b20'
  ctx.fillRect(0, 0, pic.width, pic.height)
  ctx.drawImage(canvas, 0, 0)
  pic.toBlob((blob) => download('体育馆.png', blob, 'image/png'))
})
window.onkeydown = (e) => {
  if (
    e.target.matches('input,select,textarea') ||
    document.querySelector('dialog[open]')
  )
    return
  if (e.key.toLowerCase() === 'h') {
    e.preventDefault()
    clean()
  }
  if (e.key === 'Escape') {
    if (document.body.classList.contains('clean')) clean()
    else if (tab !== 'objects') switchTab('objects')
    else select(0)
  }
  if (e.code === 'Space' && tab === 'film') {
    e.preventDefault()
    run()
  }
  if (e.key === 'Enter' && tab === 'measure') $('finish').click()
  if (e.key.toLowerCase() === 'f') focusObject()
  if ((e.metaKey || e.ctrlKey) && e.key === 'z' && tab === 'measure')
    $('undo').click()
}
async function get(url) {
  const r = await fetch(url)
  if (!r.ok) throw Error('找不到 ' + url)
  return r
}
async function load() {
  if (loading) return
  loading = true
  try {
    for (const tier of [900000, 2800000, 6200000])
      if (tier <= state.limit && tier > engine.total) {
        const data = await (await get('data/' + tier + '.bin')).arrayBuffer()
        if (data.byteLength !== (tier - engine.total) * 32)
          throw Error('预览文件不完整')
        engine.append(data)
        render()
        $('loading').hidden = true
      }
  } finally {
    loading = false
  }
}
function fail(e) {
  $('loading').hidden = false
  $('loading').textContent = e.message
  console.error(e)
}
$('quality').onchange = (e) => {
  state.limit = +e.target.value
  render()
  load().catch(fail)
}
async function init() {
  meta = await (await get('data/objects.json')).json()
  shots = await (await get('shots.json')).json()
  for (const o of meta.objects) {
    if (!groups.has(o.group)) groups.set(o.group, [])
    groups.get(o.group).push(o)
    byId.set(o.id, o)
    const rgb = [0, 2.1, 4.2].map((t) => 0.56 + 0.36 * Math.cos(o.id * 2.4 + t))
    palette.set(rgb, o.id * 3)
    o.color = 'rgb(' + rgb.map((v) => Math.round(v * 255)) + ')'
  }
  $('count').textContent = fmt(meta.count) + ' 个源高斯点'
  $('presets').innerHTML = shots
    .map((s, i) => `<button data-shot="${i}">${s.name}</button>`)
    .join('')
  all('[data-shot]').forEach((b) => (b.onclick = () => choose(+b.dataset.shot)))
  shotUI()
  engine = renderer(canvas, palette)
  resize()
  tree()
  measure()
  sync()
  await load()
}
init().catch(fail)
