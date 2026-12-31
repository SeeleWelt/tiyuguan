// Representative inputs for the editor. Empty values stay unknown until entered.
const materials = {
  混凝土: [2400, 0.7, 0.52, 0.18, 30, 0.2],
  钢材: [7850, 0.55, 0.38, 0.35, 210, 0.3],
  玻璃: [2500, 0.5, 0.4, 0.45, 70, 0.22],
  铺装: [2300, 0.72, 0.55, 0.18, 25, 0.22],
  沥青: [2300, 0.8, 0.64, 0.1, 3, 0.35],
  塑胶: [1150, 0.83, 0.7, 0.55, 0.03, 0.47],
  人工草皮: [null, 0.73, 0.6, 0.38],
  草地: [null, 0.64, 0.49, 0.28],
  植被: [],
  水面: [],
  未定: [],
}
const fields = {
  density: ['密度 kg/m³', 0],
  friction: ['静摩擦系数', 0],
  sliding: ['动摩擦系数', 0],
  bounce: ['恢复系数', 0, 1],
  young: ['杨氏模量 GPa', 0],
  poisson: ['泊松比', -1, 0.5],
  fill: ['体积填充率', 0, 1],
  mass: ['质量 kg', 0],
  stiffness: ['刚度 N/m', 0],
  damping: ['阻尼 N·s/m', 0],
  cx: ['质心偏移 X (m)'],
  cy: ['质心偏移 Y (m)'],
  cz: ['质心偏移 Z (m)'],
}
export function profile(o, scale, changes = {}) {
  const material = changes.material || o.material,
    defaults = materials[material],
    body = changes.body || '静态',
    shape =
      changes.shape ||
      (['植被', '水面', '未定'].includes(material) ? '无碰撞' : '包围盒')
  const v = Object.fromEntries(
    Object.keys(fields).map((k, i) => [k, changes[k] ?? defaults[i] ?? null]),
  )
  const dimensions = o.hi.map((x, i) => (x - o.lo[i]) * (scale || 1)),
    [x, y, z] = dimensions
  const calculated =
    scale && v.fill > 0 && v.density > 0 ? x * y * z * v.fill * v.density : null
  const mass = v.mass ?? calculated,
    inertia =
      mass && scale && shape === '包围盒'
        ? [y * y + z * z, x * x + z * z, x * x + y * y].map(
            (t) => (mass * t) / 12,
          )
        : null
  return {
    id: o.id,
    name: o.name,
    group: o.group,
    count: o.count,
    unit: scale ? 'm' : 'model',
    dimensions,
    material,
    body,
    shape,
    ...v,
    mass,
    inertia,
    overrides: Object.keys(changes),
    basis:
      '按外观假设的仿真初值。质量估算使用包围盒体积、密度和填充率。惯量按均匀长方体近似。',
  }
}
export function form(o, scale, changes) {
  const p = profile(o, scale, changes)
  const select = (key, label, list) =>
    `<label>${label}<select data-field="${key}">${list.map((v) => `<option ${v === p[key] ? 'selected' : ''}>${v}</option>`).join('')}</select></label>`
  return `<h4>物理档案 · 仿真初值</h4>${select('material', '材料', Object.keys(materials))}${select('body', '刚体', ['静态', '运动学', '动态'])}${select('shape', '碰撞近似', ['包围盒', '圆柱体', '无碰撞'])}
 ${Object.entries(fields)
   .map(
     ([key, [text, min, max]]) =>
       `<label>${text}${changes[key] != null ? ' *' : ''}<input type="number" step="any" ${min != null ? 'min=' + min : ''} ${max != null ? 'max=' + max : ''} data-field="${key}" value="${changes[key] ?? ''}" placeholder="${p[key] == null ? '待录入' : +p[key].toPrecision(5)}"></label>`,
   )
   .join('')}
 <small>惯量 XYZ (kg·m²)　${p.inertia ? p.inertia.map((t) => +t.toPrecision(4)).join(' / ') : '待定'}</small>
 <small>材料、接触参数均为假设。* 为手填，清空恢复默认。已校准且给定密度和填充率时按外框估算质量，惯量按均匀盒计算。偏移量相对外框中心。</small><button id="restore">恢复此对象初值</button>`
}
