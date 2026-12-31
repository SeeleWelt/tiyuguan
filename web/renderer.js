// Camera: target XYZ, azimuth, elevation, radius
export const sub = (a, b) => a.map((v, i) => v - b[i]),
  dot = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0)
export function camera(cam, w, h) {
  const [, , , yaw, pitch, dist] = cam,
    rad = Math.PI / 180,
    s = Math.sin(yaw * rad),
    c = Math.cos(yaw * rad),
    u = Math.sin(pitch * rad),
    v = Math.cos(pitch * rad)
  const right = [c, 0, -s],
    down = [s * u, -v, c * u],
    front = [s * v, u, c * v],
    f = h * 1.34
  const project = (p) => {
    const q = sub(p, cam),
      z = dist - dot(q, front)
    return [w / 2 + (dot(q, right) * f) / z, h / 2 + (dot(q, down) * f) / z, z]
  }
  return { right, down, front, f, project }
}
const vertex = `#version 300 es
precision highp float;
precision highp int;
uniform highp usampler2D cloud;
in uint idx;
uniform vec3 right,down,front,center;
uniform vec2 size;
uniform float distanceToCenter,focus,selected,spread;
uniform bool solo,semantic,hiddenPick;
uniform vec3 palette[144];
out vec2 uv;
flat out vec4 shade;
flat out uint code;
vec2 deriv(vec3 a,vec2 p,float k){return (vec2(dot(a,right),dot(a,down))+dot(a,front)*p/focus)*k;}
void main(){
 ivec2 address=ivec2(int(idx&2047u)*2,int(idx>>11u));
 vec4 head=uintBitsToFloat(texelFetch(cloud,address,0));
 vec3 q=head.xyz-center;float z=distanceToCenter-dot(q,front);
 if(z<.15||(solo && selected>0.&&selected!=head.w)){gl_Position=vec4(2.,2.,2.,1.);return;}
 float k=focus/z;vec2 p=vec2(dot(q,right),dot(q,down))*k;
 if(any(greaterThan(abs(p),size*.5+60.))){gl_Position=vec4(2.,2.,2.,1.);return;}
 uvec4 raw=texelFetch(cloud,address+ivec2(1,0),0);
 vec2 a=unpackHalf2x16(raw.x),b=unpackHalf2x16(raw.y),c=unpackHalf2x16(raw.z);
 vec2 A=deriv(vec3(a,b.x),p,k),B=deriv(vec3(b.y,c),p,k);
 vec2 var2=A*A+B*B+spread;float sx=sqrt(var2.x), shear=(A.x*A.y+B.x*B.y)/sx;
 float sy=sqrt(max(spread,var2.y-shear*shear));
 uv=(vec2(gl_VertexID&1,gl_VertexID>>1)*2.-1.)*2.86;
 p+=mat2(sx,shear,0.,sy)*uv;
 gl_Position=vec4(p*vec2(2.,-2.)/size,hiddenPick?1.-.4/z:0.,1.);
 shade=vec4(uvec4(raw.w,raw.w>>8u,raw.w>>16u,raw.w>>24u)&255u)/255.;code=idx+1u;
 if(semantic)shade.rgb=mix(shade.rgb,palette[int(head.w)],.83);
 if(selected>0.&&!solo)shade.rgb=head.w==selected?mix(shade.rgb,vec3(1.,.46,.09),.67):shade.rgb*.46;
}`
const fragment = `#version 300 es
precision highp float;
precision highp int;
in vec2 uv;flat in vec4 shade;flat in uint code;
uniform bool hiddenPick;
out vec4 outColor;
void main(){float r=dot(uv,uv);if(r>8.12)discard;float a=shade.a*exp(-.5*r);
 if(hiddenPick){if(a<.09)discard;outColor=vec4(uvec4(code&255u,(code>>8u)&255u,code>>16u,255u))/255.;}
 else outColor=vec4(shade.rgb*a,a);
}`
export function renderer(canvas, colors) {
  const gl = canvas.getContext('webgl2', {
    antialias: false,
    alpha: true,
    preserveDrawingBuffer: true,
  })
  if (!gl) throw Error('请使用支持 WebGL 2 的浏览器')
  const program = gl.createProgram()
  for (const [type, src] of [
    [gl.VERTEX_SHADER, vertex],
    [gl.FRAGMENT_SHADER, fragment],
  ]) {
    const sh = gl.createShader(type)
    gl.shaderSource(sh, src)
    gl.compileShader(sh)
    if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS))
      throw Error(gl.getShaderInfoLog(sh))
    gl.attachShader(program, sh)
  }
  gl.linkProgram(program)
  if (!gl.getProgramParameter(program, gl.LINK_STATUS))
    throw Error(gl.getProgramInfoLog(program))
  gl.useProgram(program)
  const loc = (name) => gl.getUniformLocation(program, name),
    tex = gl.createTexture()
  gl.bindTexture(gl.TEXTURE_2D, tex)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST)
  const orderBuffer = gl.createBuffer()
  gl.bindBuffer(gl.ARRAY_BUFFER, orderBuffer)
  const attr = gl.getAttribLocation(program, 'idx')
  gl.enableVertexAttribArray(attr)
  gl.vertexAttribIPointer(attr, 1, gl.UNSIGNED_INT, 0, 0)
  gl.vertexAttribDivisor(attr, 1)
  gl.uniform3fv(loc('palette[0]'), colors)
  gl.disable(gl.DITHER)
  let data = null,
    order,
    keys,
    capacity = 0,
    orderKey = '',
    count = 0
  const bins = new Int32Array(32768)
  function append(bytes) {
    const n = capacity + bytes.byteLength / 32,
      buf = new Uint8Array(Math.ceil(n / 2048) * 65536)
    if (data) buf.set(new Uint8Array(data.buffer, 0, capacity * 32))
    buf.set(new Uint8Array(bytes), capacity * 32)
    gl.texImage2D(
      gl.TEXTURE_2D,
      0,
      gl.RGBA32UI,
      4096,
      buf.length / 65536,
      0,
      gl.RGBA_INTEGER,
      gl.UNSIGNED_INT,
      new Uint32Array(buf.buffer),
    )
    if (gl.getError() !== gl.NO_ERROR) throw Error('显存不足，请选择较低画质')
    capacity = n
    data = new Float32Array(buf.buffer)
    order = new Uint32Array(n)
    keys = new Uint16Array(n)
    orderKey = ''
  }
  function draw(state, hit) {
    if (!data) return
    const { cam, selected, solo, semantic } = state,
      w = canvas.width,
      h = canvas.height,
      n = Math.min(capacity, state.limit),
      { front, right, down, f } = camera(cam, w, h)
    const next = [n, ...front, solo ? selected : 0].join(',')
    if (next !== orderKey) {
      bins.fill(0)
      const [a, b, c] = front,
        only = solo ? selected : 0
      for (let i = 0; i < n; i++) {
        const j = i * 8
        if (only && data[j + 3] !== only) {
          keys[i] = 0
          continue
        }
        const k =
          (16384 + (a * data[j] + b * data[j + 1] + c * data[j + 2]) * 27) | 0
        keys[i] = k
        bins[k]++
      }
      count = 0
      for (let k = 1; k < bins.length; k++) {
        const v = bins[k]
        bins[k] = count
        count += v
      }
      for (let i = 0; i < n; i++) {
        const k = keys[i]
        if (k) order[bins[k]++] = i
      }
      gl.bufferData(gl.ARRAY_BUFFER, order.subarray(0, count), gl.DYNAMIC_DRAW)
      orderKey = next
    }
    gl.viewport(0, 0, w, h)
    gl.uniform2f(loc('size'), w, h)
    for (const [k, v] of Object.entries({
      right,
      down,
      front,
      center: cam.slice(0, 3),
    }))
      gl.uniform3fv(loc(k), v)
    for (const [k, v] of Object.entries({
      distanceToCenter: cam[5],
      focus: f,
      selected,
      spread: n <= 900000 ? 0.85 : n <= 2800000 ? 0.51 : 0.34,
    }))
      gl.uniform1f(loc(k), v)
    for (const [k, v] of Object.entries({ solo, semantic, hiddenPick: !!hit }))
      gl.uniform1i(loc(k), +v)
    if (hit) {
      gl.disable(gl.BLEND)
      gl.enable(gl.DEPTH_TEST)
      gl.enable(gl.SCISSOR_TEST)
      gl.scissor(...hit, 1, 1)
    } else {
      gl.disable(gl.SCISSOR_TEST)
      gl.disable(gl.DEPTH_TEST)
      gl.enable(gl.BLEND)
      gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA)
    }
    gl.clearColor(0, 0, 0, 0)
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT)
    gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, count)
    if (hit) {
      const px = new Uint8Array(4)
      gl.readPixels(...hit, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px)
      const k = (px[0] + 256 * px[1] + 65536 * px[2] - 1) * 8
      draw(state)
      return k >= 0
        ? { id: data[k + 3], point: Array.from(data.subarray(k, k + 3)) }
        : null
    }
  }
  return {
    append,
    draw,
    gl,
    get total() {
      return capacity
    },
  }
}
