// Stadium hero. Project the SOG and its semantic labels together, then
// composite in depth order.
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <vector>
using namespace std;
struct V {
  float x, y, z;
  float dot(V v) const { return x * v.x + y * v.y + z * v.z; }
};
struct Record {
  V p;
  float label;
  _Float16 v[6];
  uint8_t c[4];
};
struct G {
  float x, y, z, a, b, c, alpha, r, g, blue, light;
};
float sat(float x) { return clamp(x, 0.f, 1.f); }
float ease(float a, float b, float x) {
  float t = sat((x - a) / (b - a));
  return t * t * (3 - 2 * t);
}
float noise(unsigned i) {
  i ^= i >> 16;
  i *= 0x7feb352d;
  i ^= i >> 15;
  i *= 0x846ca68b;
  i ^= i >> 16;
  return i * 2.3283064e-10f;
}
V operator+(V a, V b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
V operator*(V a, float t) { return {a.x * t, a.y * t, a.z * t}; }
V mix(V a, V b, float t) { return a * (1 - t) + b * t; }
const V palette[] = {{},
                     {39, 92, 160},
                     {255, 167, 55},
                     {98, 120, 243},
                     {62, 212, 255},
                     {98, 120, 243},
                     {158, 125, 255},
                     {255, 246, 200},
                     {124, 114, 246},
                     {246, 204, 119},
                     {48, 218, 164},
                     {138, 249, 222},
                     {255, 87, 89},
                     {32, 122, 152},
                     {71, 190, 128}};
// Object IDs follow the stadium label map.
V district(int id) {
  if (id <= 14)
    return palette[id];
  if (id <= 21)
    return id == 16   ? V{251, 99, 92}
           : id == 19 ? V{74, 116, 171}
           : id == 18 ? V{30, 159, 194}
                      : V{54, 211, 151};
  if (id == 25 || id == 30)
    return id == 25 ? V{93, 139, 255} : V{187, 132, 255};
  if (id == 26 || id == 31 || id == 32)
    return {255, 196, 88};
  if (id == 22 || id == 27)
    return {51, 99, 142};
  if (id < 33)
    return {55, 187, 218};
  if (id < 48)
    return id % 2 ? V{100, 160, 255} : V{114, 126, 233};
  if (id < 72)
    return id % 2 ? V{44, 204, 201} : V{56, 155, 207};
  if (id < 74)
    return {37, 203, 255};
  if (id >= 76 && id <= 107)
    return {91, 232, 155};
  if (id >= 108 && id <= 111)
    return {255, 184, 59};
  if (id >= 124 && id <= 130)
    return {30, 160, 135};
  if (id >= 112 && id <= 117)
    return {35, 64, 89};
  return id == 123 ? V{54, 97, 144} : V{60, 110, 148};
}
// Illustrative contact on a locally fitted tangential patch, in model units.
// Successive flights decay geometrically. Return time since each impact.
struct Contact {
  float age, altitude, visible;
  Contact(float time) {
    age = time - 10.13f;
    visible = ease(9.27f, 9.51f, time) * ease(12.29f, 12.00f, time);
    constexpr float gravity = 124, drop = .8f, rebound = .6f;
    float duration = 2 * drop * rebound;
    if (age < 0) {
      altitude = .5f * gravity * (drop * drop - powf(max(0.f, drop + age), 2));
      return;
    }
    while (age > duration && duration > .18f) {
      age -= duration;
      duration *= rebound;
    }
    altitude = .5f * gravity * age * max(0.f, duration - age);
  }
};
// Surface normal in camera space, with overhead strip lights and a warm roof
// reflection.
V sphere(V n) {
  V r = n * (2 * n.z) + V{0, 0, -1};
  V c = mix({12, 45, 87}, {128, 207, 249}, ease(.01f, -.93f, r.y));
  c = mix(c, {26, 29, 49}, ease(.0f, .12f, r.y));
  c = mix(c, {241, 150, 61}, ease(.28f, .95f, r.y));
  float rim = powf(1 - n.z, 2.3f);
  float strip =
      ease(.22f, .025f, abs(r.y + .51f + .29f * r.x)) * ease(.9f, .35f, r.x);
  float key = powf(max(0.f, r.dot({-.46f, -.68f, .57f})), 16);
  float edge = ease(.115f, .0f, abs(r.x - .83f)) * ease(.56f, -.04f, r.y);
  return c + V{178, 246, 255} * (rim + strip * .67f + key + edge) +
         V{66, 149, 190} * ease(.08f, 0, abs(r.y + .04f));
}
// Bake six faces of a world-aligned cubemap from a continuous cloud volume
// once so the same billows remain visible as the camera turns and loops.
struct Sky {
  static constexpr int N = 1536;
  vector<V> tex;
  static float value(float x, float y, float z) {
    int a = floor(x), b = floor(y), c = floor(z);
    float u = ease(0, 1, x - a), v = ease(0, 1, y - b), w = ease(0, 1, z - c);
    auto row = [&](int dy, int dz) {
      unsigned key =
          unsigned(a) + unsigned(b + dy) * 1973u + unsigned(c + dz) * 178927u;
      return noise(key) * (1 - u) + noise(key + 1) * u;
    };
    return ((1 - v) * row(0, 0) + v * row(1, 0)) * (1 - w) +
           ((1 - v) * row(0, 1) + v * row(1, 1)) * w;
  }
  static float density(float x, float y, float z) {
    float f = 0, weight = .53f;
    for (int i = 0; i < 6; i++) {
      f += weight * value(x, y, z);
      weight *= .52f;
      x = x * 2.05f + 11;
      y = y * 2.03f + 20;
      z = z * 2.07f + 33;
    }
    return f;
  }
  // Cubemap coordinates follow +X, -X, +Y, -Y, +Z, -Z, rows top to bottom.
  static V faceRay(int f, float s, float t) {
    V d[] = {{1, -t, -s}, {-1, -t, s}, {s, 1, t},
             {s, -1, -t}, {s, -t, 1},  {-s, -t, -1}};
    return d[f] * (1 / sqrtf(d[f].dot(d[f])));
  }
  static V environment(V d) {
    float v = (.004f - d.y) / .334f;
    V blue = mix({32, 118, 209}, {193, 224, 248}, ease(-.16f, 1.0f, v));
    if (v < -.4f)
      return blue;
    V ground = mix({156, 199, 226}, {24, 65, 106}, ease(.92f, 2.88f, v));
    if (v > 1.2f)
      return ground;
    // Continuous noise in world coordinates, including the face edges.
    float x = 11 + d.x * 6.4f, y = v * 2.55f, depth = 7 + d.z * 6.4f;
    float cover = 0;
    V light{};
    for (int layer = 0; layer < 25 && cover < .998f; layer++) {
      float z = layer * .079f;
      float billow = density(x, y, depth + z);
      float base = .70f + .14f * (z - .9f) + .085f * value(x * 2, 3, depth + z);
      float bottom = ease(base + .048f, base - .06f, v);
      float threshold =
          .557f + .23f * ease(.58f, .0f, v) + .18f * (z - 1) * (z - 1);
      float a = (1 - cover) * bottom *
                ease(threshold - .007f, threshold + .073f, billow) * .59f;
      if (a < .0001f)
        continue;
      float lit = density(x - .05f, y - .085f, depth + z - .07f);
      float l = sat(.78f + 3.9f * (billow - lit) - .38f * ease(.53f, .8f, v));
      light = light + mix({166, 199, 227}, {255, 255, 255}, l) * a;
      cover += a;
    }
    return mix(light + blue * (1 - cover), ground, ease(.79f, 1.2f, v));
  }
  void bake() {
    tex.resize(6 * N * N);
    vector<thread> workers;
    for (int t = 0; t < 8; t++)
      workers.emplace_back([&, t] {
        for (int j = t; j < 6 * N; j += 8)
          for (int i = 0; i < N; i++) {
            V d = faceRay(j / N, 2.f * i / (N - 1) - 1,
                          2.f * (j % N) / (N - 1) - 1);
            tex[j * N + i] = environment(d);
          }
      });
    for (auto &th : workers)
      th.join();
  }
  V sample(V d) const {
    float x = abs(d.x), y = abs(d.y), z = abs(d.z), s, t;
    int f;
    if (x >= y && x >= z) {
      f = d.x > 0 ? 0 : 1;
      s = (f == 0 ? -d.z : d.z) / x;
      t = -d.y / x;
    } else if (y >= z) {
      f = d.y > 0 ? 2 : 3;
      s = d.x / y;
      t = (f == 2 ? d.z : -d.z) / y;
    } else {
      f = d.z > 0 ? 4 : 5;
      s = (f == 4 ? d.x : -d.x) / z;
      t = -d.y / z;
    }
    s = sat(.5f + .5f * s) * (N - 1);
    t = sat(.5f + .5f * t) * (N - 1);
    int i = min(N - 2, int(s)), j = min(N - 2, int(t));
    auto line = [&](int row) {
      int idx = (f * N + row) * N + i;
      return mix(tex[idx], tex[idx + 1], s - i);
    };
    return mix(line(j), line(j + 1), t - j);
  }
};
struct Pixel {
  float r = 0, g = 0, b = 0, alpha = 0, light = 0;
};
int main(int argc, char **argv) {
  if (argc < 4)
    return 1;
  bool wide = argc > 4;
  bool particles = argc > 5;
  bool chat = argc > 6;
  bool bridge = argc > 7;
  int w = atoi(argv[1]), h = atoi(argv[2]), n = atoi(argv[3]);
  static_assert(sizeof(Record) == 32);
  vector<Record> src(n);
  FILE *f = fopen("build/film.bin", "rb");
  if (!f || fread(src.data(), 32, n, f) != src.size())
    return 2;
  fclose(f);
  constexpr int S = 48, T = 8;
  int nx = (w + S - 1) / S, ny = (h + S - 1) / S;
  vector<vector<G>> bins(nx * ny);
  vector<Pixel> pix(w * h);
  vector<uint8_t> rgb(w * h * 3);
  V target;
  float yaw, pitch, dist;
  float time, bank, shift, vertical, focal, unit = h / 1080.f;
  if (w % 4 || h % 4)
    return 4;
  // Same ID-indexed palette and blend as web/app.js and web/renderer.js.
  V webColor[144];
  for (int id = 0; id < 144; ++id) {
    auto channel = [id](double t) {
      return float(255 * (.56 + .36 * cos(id * 2.4 + t)));
    };
    webColor[id] = {channel(0), channel(2.1), channel(4.2)};
  }
  Sky sky;
  if (particles)
    sky.bake();
  int count = 0;
  for (int j = 0; j < n; j++) {
    auto &r = src[j];
    float dx = r.p.x - 11, dz = r.p.z - 12;
    if (r.c[3] < 9 || r.p.y < -4 || (!wide && dx * dx + dz * dz > 355 * 355) ||
        (r.label > 14 && j > (wide ? 8300000 : 6200000)) ||
        (r.label != 2 && j > 12800000))
      continue;
    src[count++] = r;
  }
  n = count;
  while (scanf("%f%f%f%f%f%f%f%f%f%f%f", &time, &target.x, &target.y, &target.z,
               &yaw, &pitch, &dist, &bank, &shift, &vertical, &focal) == 11) {
    // Track and roof selections use source IDs, including at occlusion edges.
    float context = 0, tracks = 0, roofs = 0, west = 0;
    if (chat && scanf("%f%f%f%f", &context, &tracks, &roofs, &west) != 4)
      return 6;
    float sy = sin(yaw), cy = cos(yaw), sp = sin(pitch), cp = cos(pitch);
    V r0{cy, 0, -sy}, d0{sy * sp, -cp, cy * sp}, front{sy * cp, sp, cy * cp};
    V right = r0 * cos(bank) + d0 * (-sin(bank)),
      down = r0 * sin(bank) + d0 * cos(bank);
    float cx = w * shift, cy0 = h * vertical;
    focal *= h;
    vector<thread> threads;
    // Time crosses zero in mid-orbit. Keep per-particle velocities continuous
    // there.
    float wrap = time > 9 ? time - 14.8f : time;
    float drift = ease(-2.9f, -.48f, wrap) * (1 - ease(-.47f, 1.92f, wrap));
    float isolate = ease(7.28f, 8.83f, time) * (1 - ease(11.77f, 13.22f, time));
    float real = ease(.33f, 2.64f, wrap) * (1 - ease(3.97f, 5.92f, time));
    float finish = ease(11.72f, 13.24f, time);
    float wave = -190 + 380 * sat((time - 3.78f) / 2.08f);
    float line = -420 + 840 * sat((wrap + 1.07f) / 5.15f);
    float focusWave = -112 + 242 * sat((time - 8.21f) / 2.88f);
    if (wide) {
      wave = -540 + 1080 * sat((time - 3.26f) / 2.75f);
      line = -550 + 1100 * sat((wrap + 1.68f) / 6.19f);
      isolate = ease(7.12f, 8.48f, time) * (1 - ease(12.12f, 13.28f, time));
      focusWave = -113 + 245 * sat((time - 8.13f) / 1.62f);
    }
    // Particle paths share a clock across the loop. The first frame already
    // describes the entire campus. A moving front turns points into surfaces.
    bool intro = particles && (time < 4.55f || time > 12.1f);
    float frontX = -636 + 1272 * sat((wrap - .23f) / 2.32f);
    float plume = .47f * ease(-2.6f, -1.25f, wrap) * ease(2.7f, .58f, wrap);
    if (particles) {
      drift = 0;
      wave = time > 13.f ? -600 : -560 + 1120 * sat((time - 3.05f) / 1.76f);
    }
    float studio = ease(6.55f, 8.16f, time) * ease(13.65f, 12.03f, time);
    float daylight = ease(.4f, 2.57f, wrap) * ease(7.98f, 6.65f, time);
    Contact contact(time);
    float radius3 = 4.25f;
    V center{-78, 42.43f + 27 * isolate + radius3 + contact.altitude, 14};
    V rel = center + target * (-1);
    float cx3 = right.dot(rel), cy3 = down.dot(rel),
          cz3 = dist - front.dot(rel);
    for (auto &list : bins)
      list.clear();
    fill(pix.begin(), pix.end(), Pixel{});
    // Separate tile lists per producer avoid locks during projection.
    vector<vector<vector<G>>> local(T, vector<vector<G>>(nx * ny));
    for (int t = 0; t < T; t++)
      threads.emplace_back([&, t] {
        for (int j = t * n / T; j < (t + 1) * n / T; j++) {
          const Record &r = src[j];
          int id = int(r.label);
          bool main = id <= 14, roof = id == 2;
          float seed = noise(j), sweep = r.p.x * .83f + r.p.z * .5f;
          float solid = ease(-21, 21, line - sweep) * ease(.05f, .68f, wrap) *
                        (1 - ease(7.32f, 8.36f, time - sweep * .0028f));
          if (wide)
            solid = ease(-24, 24, line - sweep) * ease(.08f, .76f, wrap) *
                    (1 - ease(6.98f, 7.91f, time + abs(sweep) * .0015f));
          if (roof)
            solid =
                max(solid, ease(6, 7, time) * (1 - ease(11.76f, 12.77f, time)));
          if (wide && roof)
            solid =
                max(solid, ease(6, 7, time) * (1 - ease(12.33f, 13.03f, time)));
          float phase = 0, energy = 0;
          if (intro) {
            phase = frontX - (r.p.x + .46f * r.p.z +
                              18.f * sinf(r.p.z * .035f) - r.p.y * .29f);
            energy = .35f * ease(45, 0, abs(phase + 38));
            if (time < 4.55f)
              solid = ease(-74, 74, phase);
            // Resolve the track to particles only after the ascending shot has cleared the seats.
            if (bridge && time > 13.f)
              solid = ease(13.96f, 13.43f, time);
          }
          if (!wide && !main)
            solid *= 1 - ease(4.15f, 5.84f, time);
          float prob = roof ? .19f : main ? .094f : .024f;
          float campus = intro ? ease(-2.57f, -1.06f, wrap) : 0;
          float weight =
              main ? .076f
              : (id == 25 || id == 30 || id == 16 || id == 26 || id == 31)
                  ? .11f
                  : .048f;
          prob += (weight - prob) * campus;
          if (solid == 0 && seed > prob)
            continue;
          float u = noise(j + 98219), v = noise(j + 191987),
                rnd = noise(j + 37247);
          V pos = r.p;
          if (roof)
            pos.y += 27 * isolate;
          float flying = 0;
          if (intro && plume > 0 && seed < prob && solid < 1) {
            // A fixed core preserves silhouettes while a sparse subset arcs
            // into the same points, staggered by elevation and scan phase.
            float wing = ease(.956f, .998f, u);
            flying = wing * plume * (1 - solid) * ease(24, -85, phase);
            float theta = wrap * 2.9f + r.p.z * .017f + v * 1.7f;
            pos.y += flying * (10 + 115 * rnd * rnd + 21 * sinf(theta));
            pos.x += flying * (-122 + 36 * cosf(theta) + 30 * (v - .5f));
            pos.z += flying * (59 * sinf(theta) + 38 * (v - .5f));
            pos.y += energy * (1 - solid) * (3 + 13 * v);
          }
          // Outer stream curls around the tighter particle shell in world
          // space.
          if (drift > 0) {
            float scatter = drift * drift * (particles ? 1 - solid : 1),
                  m = scatter * (.018f + u * u * u * u * 1.6f);
            float theta = m * (.68f + v * .44f) - scatter * .15f;
            float cs = cos(theta), sn = sin(theta), dx = pos.x - 11,
                  dz = pos.z - 12;
            pos.x = 11 + (dx * cs + dz * sn) * (1 + m * .73f) +
                    (rnd - .5f) * m * 40;
            pos.z =
                12 + (dz * cs - dx * sn) * (1 + m * .73f) + (v - .5f) * m * 40;
            pos.y += m * (rnd * 159 - 40) + sin(.052f * dz + wrap * 2) * m * 10;
          }
          V q{pos.x - target.x, pos.y - target.y, pos.z - target.z};
          float z = dist - front.dot(q);
          if (z < (bridge ? 0.8f : 13.f))
            continue;
          float k = focal / z, x = right.dot(q) * k, y = down.dot(q) * k;
          if (x + cx < -52 || y + cy0 < -52 || x + cx > w + 52 ||
              y + cy0 > h + 52)
            continue;
          float a = .32f, b = 0, c = .32f, alpha = r.c[3] / 255.f;
          // The camera passes underneath the east canopy en route to the track.
          if (bridge) {
            alpha *= ease(.8f, 5.f, z);
            if (id == 4 || id == 5)
              alpha *= ease(30.f, 85.f, dist);
          }
          V color{};
          float light = 0;
          float shade =
              main ? 1.f
                   : .82f * ease(330, 108, hypotf(r.p.x - 11, r.p.z - 12));
          if (wide && !main)
            shade = ease(483, 210, hypotf(r.p.x - 11, r.p.z - 12));
          if (solid > 0) {
            for (int m : {0, 3}) {
              V axis{float(r.v[m]), float(r.v[m + 1]), float(r.v[m + 2])};
              float dz = front.dot(axis) / focal,
                    l = (right.dot(axis) + x * dz) * k,
                    d = (down.dot(axis) + y * dz) * k;
              a += l * l;
              b += l * d;
              c += d * d;
            }
            float l = r.c[0] * .25f + r.c[1] * .64f + r.c[2] * .11f;
            V actual{float(r.c[0]), float(r.c[1]), float(r.c[2])};
            actual = mix(actual, {l, l, l}, .18f) * 1.14f + V{-13, -5, 1};
            float semantic = ease(-15, 15, wave - sweep),
                  band = ease(5, 0, abs(wave - sweep));
            if (particles) {
              semantic = ease(-86, 86, wave - sweep);
              band = 0;
            }
            if (main || wide) {
              if (wide && !main)
                actual = mix(V{6, 17, 30}, actual, .52f + .38f * shade);
              if (particles) {
                V raw{float(r.c[0]), float(r.c[1]), float(r.c[2])};
                color = mix(raw, mix(raw, webColor[id], .83f), semantic);
                if (chat && context > 0) {
                  float selected = (id == 12 || id == 16) ? tracks
                                   : roof ? max(roofs, west)
                                   : id == 4 ? roofs : 0.f;
                  float dim = max({tracks, roofs, west});
                  V base = mix(raw, V{.55f*l, .64f*l, .74f*l}, dim * .83f);
                  V accent = (id == 16 || id == 2) ? V{70, 220, 255}
                                                  : V{255, 186, 72};
                  V detail = accent * (.75f + .0023f*l);
                  color = mix(color, mix(base, detail, selected), context);
                }
              } else
                color =
                    mix(actual, district(id) * (.62f + .00275f * l), semantic);
              if (roof) {
                float spec = ease(25, 0, abs(pos.z - focusWave)) *
                             (particles ? .17f : 1.f);
                V alloy =
                    mix(actual, V{255, 164, 66} * (.28f + l * .004f), .58f) +
                    V{65, 64, 46} * spec;
                if (wide) {
                  float dz = pos.z - 14, dx = pos.x + 78;
                  float depth =
                      44.28f + .079f * (pos.x + 56) - .00272f * dz * dz - r.p.y;
                  float steel = ease(.85f, 2.35f, depth);
                  V bronze = V{238, 158, 65} * (.14f + .0043f * l);
                  V chrome = V{108, 181, 219} * (.16f + .005f * l);
                  alloy = mix(bronze, chrome, steel) + V{60, 54, 43} * spec;
                  float d = hypotf(dx, dz), hit = time - 10.13f;
                  auto ripple = [&](float sec) {
                    return ease(-.06f, .025f, sec) * ease(1.52f, .45f, sec) *
                           ease(6.f, 0, abs(d - 55 * sec));
                  };
                  float heat = ripple(hit) + .72f * ripple(hit - .96f) +
                               .44f * ripple(hit - 1.536f);
                  if (particles) {
                    alloy = mix(actual, V{140, 177, 199} * (.27f + l * .0039f),
                                .40f);
                    alloy = mix(alloy, chrome, .74f * steel);
                    heat *= .56f;
                  }
                  float stretch =
                      ease(9.05f, 10.15f, time) * ease(12.48f, 11.93f, time);
                  float grid =
                      min(abs(remainderf(dx, 6)), abs(remainderf(dz, 6)));
                  float field =
                      particles ? 0
                                : ease(.53f, .0f, grid) * stretch * (1 - steel);
                  alloy =
                      alloy + V{68, 102, 145} * field + V{52, 121, 165} * heat;
                  light += .48f * heat + .18f * field;
                  float shadow = expf(-d * d / (16 + 1.8f * contact.altitude)) *
                                 contact.visible *
                                 expf(-.105f * contact.altitude);
                  alloy = alloy * (1 - .87f * shadow);
                  light *= 1 - shadow;
                }
                color = mix(color, alloy, isolate);
                light += spec * isolate * .45f;
              }
              color = color + V{127, 233, 250} * band;
              light += band * .65f;
            } else
              color =
                  mix(V{5, 16, 28}, mix(actual, V{l * .56f, l * .77f, l}, .45f),
                      shade * (.22f + .78f * real));
            float pulse = ease(8, 0, abs(line - sweep)) * ease(.1f, .6f, wrap);
            if (particles)
              pulse = 0;
            color = color + V{92, 160, 193} * pulse;
            light += pulse * .50f;
          }
          if (solid < 1) {
            if (seed > prob)
              alpha *= solid * solid;
            else {
              float vivid = seed / prob,
                    glint =
                        .54f + rnd * .51f +
                        .23f * sin((13.f * 2.f * float(M_PI) / 14.8f) * time +
                                   rnd * 67.f);
              float radius = (.34f + .55f * v * v) * sqrtf(k * .21f * unit);
              float big = ease(135, 25, z) * drift;
              radius += big * unit * (3 + 9 * v);
              if (intro)
                radius += unit * campus * (.045f + .095f * v + .16f * energy);
              float d2 = max(.14f, radius * radius);
              a = d2 + (a - d2) * solid;
              b *= solid;
              c = d2 + (c - d2) * solid;
              V base = main ? V{34, 166, 255} : V{46, 117, 182};
              if (roof || id == 4)
                base = {72, 221, 255};
              if (vivid < .12f)
                base = {215, 248, 255};
              if (vivid < .024f)
                base = {255, 181, 88};
              float dim =
                  main ? (.50f + .50f * (1 - isolate)) : (.16f + .84f * shade);
              if (!main)
                dim *= .82f - .59f * ease(3.6f, 6, time) * (1 - finish);
              if (isolate > 0 && !roof)
                dim *= 1 - .23f * isolate;
              float sparkle = glint * dim * (1 - .78f * big);
              if (intro) {
                bool field = id == 12 || id == 16;
                bool arch = roof || id == 4 || id == 25 || id == 30 ||
                            id == 26 || id == 31;
                float lum = (r.c[0] + r.c[1] + r.c[2]) / 765.f;
                float sil = field  ? 1
                            : arch ? .92f
                            : main ? .64f
                                   : .36f + .36f * ease(1, 26, r.p.y);
                V cold = mix({17, 85, 196}, {68, 213, 255},
                             min(1.f, sil * lum * 1.6f));
                if (field || id == 26 || id == 31)
                  cold = {154, 215, 232};
                if (id == 10 || id == 15)
                  cold = {23, 105, 170};
                if (arch)
                  cold = {51, 203, 255};
                float crest = ease(
                    17, 0,
                    abs(hypotf(pos.x - 11, pos.z - 12) - 115 - 165 * wrap));
                cold = mix(cold, {176, 246, 255}, crest * .12f);
                if (vivid < .067f)
                  cold = {210, 253, 255};
                if (vivid < .016f)
                  cold = {213, 239, 251};
                if (flying > .1f)
                  cold = v < .18f ? V{255, 163, 53} : V{66, 163, 255};
                base = mix(base, cold + V{70, 104, 67} * energy, campus);
                float power = glint *
                              (.18f + .58f * sil + .41f * lum + .07f * crest +
                               .15f * energy) *
                              (main    ? 1.f
                               : field ? 1.27f
                                       : 1.18f);
                sparkle += (power - sparkle) * campus;
                if (flying > 0) {
                  float length =
                      unit * flying * (.5f + v * v * 5.1f) * (1 + energy);
                  float sx = length * .83f, sy = length * (rnd * .85f - .08f);
                  a += sx * sx;
                  b += sx * sy;
                  c += sy * sy;
                }
              }
              color = mix(base * (1.13f * sparkle), color, solid);
              light = light * solid + (1 - solid) * sparkle;
              float fade = 1 - campus * flying * .72f;
              alpha = alpha * solid +
                      (1 - solid) * (.45f + .5f * rnd) *
                          (main ? 1 : shade + campus * (1 - shade)) * fade;
            }
          }
          if (wide && !main)
            alpha *= 1 - isolate * (1 - solid);
          if (alpha < .012f)
            continue;
          x += cx;
          y += cy0;
          float rx = min(62.f, 2.8f * sqrtf(a)),
                ry = min(62.f, 2.8f * sqrtf(c)), det = a * c - b * b;
          G g{x,     y,       z,       c / det, -b / det, a / det,
              alpha, color.x, color.y, color.z, light};
          for (int row = max(0, int(y - ry) / S);
               row <= min(ny - 1, int(y + ry) / S); row++)
            for (int col = max(0, int(x - rx) / S);
                 col <= min(nx - 1, int(x + rx) / S); col++)
              local[t][row * nx + col].push_back(g);
        }
      });
    for (auto &t : threads)
      t.join();
    threads.clear();
    atomic<int> jobs{0};
    for (int t = 0; t < T; t++)
      threads.emplace_back([&] {
        for (;;) {
          int i = jobs++;
          if (i >= nx * ny)
            break;
          int x0 = i % nx * S, y0 = i / nx * S, x1 = min(w, x0 + S),
              y1 = min(h, y0 + S);
          auto &list = bins[i];
          for (auto &l : local)
            list.insert(list.end(), l[i].begin(), l[i].end());
          sort(list.begin(), list.end(), [](G a, G b) { return a.z < b.z; });
          for (const auto &g : list) {
            float det = g.a * g.c - g.b * g.b;
            float rx = min(65.f, 2.85f * sqrtf(g.c / det)),
                  ry = min(65.f, 2.85f * sqrtf(g.a / det));
            for (int y = max(y0, int(g.y - ry)); y < min(y1, int(g.y + ry) + 1);
                 y++)
              for (int x = max(x0, int(g.x - rx));
                   x < min(x1, int(g.x + rx) + 1); x++) {
                Pixel &p = pix[y * w + x];
                if (p.alpha > .996f)
                  continue;
                float u = x + .5f - g.x, v = y + .5f - g.y,
                      r2 = g.a * u * u + 2 * g.b * u * v + g.c * v * v;
                if (r2 > 8.f)
                  continue;
                float a = (1 - p.alpha) * g.alpha * expf(-.5f * r2);
                p.r += a * g.r;
                p.g += a * g.g;
                p.b += a * g.blue;
                p.light += a * g.light;
                p.alpha += a;
              }
          }
        }
      });
    for (auto &t : threads)
      t.join();
    threads.clear();
    // Diffuse emissive highlights at quarter resolution.
    int bw = w / 4, bh = h / 4;
    vector<V> glow(bw * bh), tmp(bw * bh);
    for (int y = 0; y < h; y++)
      for (int x = 0; x < w; x++) {
        const Pixel &p = pix[y * w + x];
        auto &l = glow[y / 4 * bw + x / 4];
        l = l + V{p.r, p.g, p.b} * (p.light / 16);
      }
    int radius = max(1, int(unit * 3));
    for (int pass = 0; pass < 2; pass++) {
      float k = 1.f / (2 * radius + 1);
      for (int y = 0; y < bh; y++)
        for (int x = 0; x < bw; x++) {
          V a{};
          for (int dx = -radius; dx <= radius; dx++)
            a = a + glow[y * bw + clamp(x + dx, 0, bw - 1)];
          tmp[y * bw + x] = a * k;
        }
      for (int y = 0; y < bh; y++)
        for (int x = 0; x < bw; x++) {
          V a{};
          for (int dy = -radius; dy <= radius; dy++)
            a = a + tmp[clamp(y + dy, 0, bh - 1) * bw + x];
          glow[y * bw + x] = a * k;
        }
    }
    for (int t = 0; t < T; t++)
      threads.emplace_back([&, t] {
        for (int y = t; y < h; y += T)
          for (int x = 0; x < w; x++) {
            int idx = y * w + x;
            Pixel p = pix[idx];
            float u = float(x) / w, v = float(y) / h;
            float dx = u - (wide ? .50f : .63f), dy = v - .45f;
            float mask = wide ? 1.f : ease(.117f, .439f, u),
                  vignette = sat(1 - .65f * dx * dx - 1.26f * dy * dy);
            float grain = (noise(idx) - .5f) * 2.4f;
            V bg = V{3, 8, 16} + V{6, 19, 33} * (vignette * vignette * mask);
            if (particles) {
              V ray = right * ((x + .5f - cx) / focal) +
                      down * ((y + .5f - cy0) / focal) + front * (-1.f);
              V env = sky.sample(ray);
              float shade =
                  ease(.12f, .58f, v) * (1 - daylight) * .72f + studio * .18f;
              bg = mix(env, V{6, 19, 38}, shade);
            }
            V col = V{p.r, p.g, p.b} * (1.f / max(.79f, p.alpha)) +
                    bg * (1 - sat(p.alpha * 1.3f));
            col = col + glow[y / 4 * bw + x / 4] * .65f;
            float preserve =
                particles ? ease(3.68f, 4.72f, time) * ease(7.86f, 7.07f, time)
                          : 0;
            V ungraded = col;
            col = mix(bg, col,
                      (.08f + .92f * mask) * (.47f + .53f * vignette) *
                          (wide ? (.74f + .26f * ease(.0f, .18f, v))
                                : (.29f + .71f * ease(.0f, .2f, v))));
            col = mix(col, ungraded, particles ? 1.f : preserve);
            if (wide && contact.visible > 0 && cz3 > radius3) {
              // Intersect a camera ray with the sphere for correct perspective
              // at close range.
              float ax = (x + .5f - cx) / focal, ay = (y + .5f - cy0) / focal;
              float a = ax * ax + ay * ay + 1, b = ax * cx3 + ay * cy3 + cz3;
              float z = b / a, du = ax * z - cx3, dv = ay * z - cy3,
                    dw = z - cz3;
              float delta = radius3 - sqrtf(du * du + dv * dv + dw * dw);
              float px = delta * focal / z;
              if (px > -16 * unit) {
                float depth =
                    z - sqrtf(max(0.f, (2 * radius3 - delta) * delta / a));
                V normal{(ax * depth - cx3) / radius3,
                         (ay * depth - cy3) / radius3, (cz3 - depth) / radius3};
                col = col + V{14, 52, 69} *
                                (contact.visible * ease(-16 * unit, 0, px));
                col = mix(col, sphere(normal),
                          contact.visible * ease(-.85f, .85f, px));
              }
            }
            for (int j = 0; j < 3; j++) {
              float val = j == 0 ? col.x : j == 1 ? col.y : col.z;
              if (val > 217 && preserve < .98f)
                val = 217 + (val - 217) / (1 + (val - 217) / 45);
              rgb[idx * 3 + j] = clamp(val + grain, 0.f, 255.f);
            }
          }
      });
    for (auto &t : threads)
      t.join();
    if (fwrite(rgb.data(), 1, rgb.size(), stdout) != rgb.size())
      return 5;
  }
}
