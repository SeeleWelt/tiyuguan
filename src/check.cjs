const { chromium } = require('playwright-core'),
  assert = require('node:assert/strict'),
  fs = require('node:fs')
;(async () => {
  fs.mkdirSync('build', { recursive: true })
  const browser = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: ['--enable-unsafe-swiftshader'],
  })
  try {
    const p = await browser.newPage({ viewport: { width: 1440, height: 900 } }),
      errors = []
    p.on('pageerror', (e) => errors.push(e.message))
    p.on('console', (m) => {
      if (m.type() === 'error') errors.push(m.text())
    })
    const click = (s) => p.locator(s).click({ timeout: 12000 }),
      snap = (name) =>
        p.screenshot({ path: 'build/' + name + '.jpg', quality: 92 }),
      text = (s) => p.locator(s).textContent()
    await p.goto(
      process.argv[2] ||
        require('node:url').pathToFileURL(process.cwd() + '/体育馆.html').href,
    )
    await p.waitForFunction(() =>
      document.querySelector('#status').textContent.includes('2,800,000'),
    )
    await snap('home')
    await p.mouse.click(643, 510)
    console.log('roof', await text('#details'))
    assert.match(await text('#details'), /挑棚/)
    await click('#box')
    await snap('picked')
    await click('#solo')
    await snap('solo')
    await click('#home')
    await click('#semantic')
    await snap('semantic')
    await click('#real')
    await click('[data-tab=measure]')
    await p.mouse.click(848, 474)
    await p.mouse.click(947, 512)
    console.log('length', await text('#result'))
    assert.match(await text('#result'), /距离/)
    await snap('measure')
    await click('[data-mode=area]')
    for (const xy of [
      [853, 475],
      [930, 474],
      [933, 501],
    ])
      await p.mouse.click(...xy)
    assert.match(await text('#result'), /水平面积/)
    await click('#finish')
    await click('#undo')
    await click('[data-mode=scale]')
    await p.mouse.click(811, 455)
    await p.mouse.click(910, 496)
    await p.fill('#scaleForm input', '40')
    await click('#scaleForm button')
    assert.match(await text('#result'), /40.00 m/)
    await click('[data-tab=physics]')
    await p.fill('[data-field=density]', '2280')
    await p.locator('[data-field=density]').press('Tab')
    await snap('physics')
    await click('#export')
    const dl = p.waitForEvent('download')
    await click('#json')
    const json = JSON.parse(fs.readFileSync(await (await dl).path()))
    assert.equal(json.profiles.find((o) => o.id === 3).density, 2280)
    await click('.close:is(dialog button)')
    await click('[data-tab=film]')
    await click('[data-shot="2"]')
    await click('#addKey')
    await p.mouse.move(820, 330)
    await p.mouse.wheel(0, -160)
    await p.waitForTimeout(400)
    await click('#addKey')
    await p.fill('#seconds', '1')
    await click('#play')
    await p.waitForFunction(
      () =>
        document.querySelector('#timeline').value === '1000' &&
        document.querySelector('#play').textContent === '播放',
    )
    await snap('film')
    const shot = p.waitForEvent('download')
    await click('#saveShot')
    await (await shot).saveAs('build/camera-test.json')
    assert.notDeepEqual(
      JSON.parse(fs.readFileSync('build/camera-test.json')).keys[0],
      JSON.parse(fs.readFileSync('build/camera-test.json')).keys[1],
    )
    await p.keyboard.press('h')
    assert.equal(await p.locator('header').isVisible(), false)
    await p.keyboard.press('Escape')
    await click('[data-tab=objects]')
    await p.fill('#query', '高杆灯')
    assert.equal(await p.locator('#tree button').count(), 4)
    await click('[data-id="108"]')
    await click('#solo')
    await snap('pole')
    await click('#home')
    await p.selectOption('#quality', '6200000')
    await p.waitForFunction(() =>
      document.querySelector('#status').textContent.includes('6,200,000'),
    )
    await snap('high')
    await p.setViewportSize({ width: 390, height: 844 })
    await snap('mobile')
    console.log(errors)
    assert.deepEqual(errors, [])
    console.log('OK')
  } finally {
    await browser.close()
  }
})().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
