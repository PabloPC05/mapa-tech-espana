const { chromium, webkit } = require('playwright')
const assert = require('node:assert/strict')
const { pathToFileURL } = require('node:url')
const path = require('node:path')
const root = path.resolve(__dirname, '../../prototipo')
const local = (file) => pathToFileURL(path.join(root, file)).href

async function test(engine) {
  const browser = await engine.launch()
  try {
    const page = await browser.newPage({
      viewport: { width: 390, height: 844 },
      hasTouch: true,
      isMobile: true,
    })
    page.setDefaultTimeout(12000)
    await page.route('https://**', (route) => route.abort())
    await page.goto(local('campus.html'))
    assert.equal(await page.locator('iframe[title="Impacthon Rush"]').count(), 0)
    await page.fill('#query', 'Thony')
    await page.press('#query', 'Enter')
    const frame = page.frameLocator('iframe[title="Impacthon Rush"]')
    for (let i = 0; i < 5; i++) await frame.locator('#unlock').tap()
    await frame.locator('#start').tap()
    await page.getByRole('button', {name:'Volver al mapa'}).tap()
    await page.waitForSelector('iframe[title="Impacthon Rush"]', { state: 'detached' })

    if (process.env.OSIX_TEST_URL) {
      await page.emulateMedia({ reducedMotion: 'reduce' })
      await page.goto(process.env.OSIX_TEST_URL)
      const map = page.frameLocator('#eventos iframe')
      const mascot = page.locator('#features .art.impact .sprite')
      async function directAccess(context, sprite, label) {
        for (let i = 0; i < 5; i++) await sprite.tap()
        const game = context.frameLocator('dialog.rush iframe')
        await game.locator('#start').tap()
        await context.getByRole('button', {name:label}).tap()
        await context.locator('dialog.rush').waitFor({ state: 'detached' })
      }
      await directAccess(page, mascot, 'Volver a la portada')
      await mascot.tap()
      const ticket = map.locator('#ticket .art.impact .sprite')
      await ticket.waitFor({state:'visible'})
      await directAccess(map, ticket, 'Volver a la ficha')
      await map.locator('#ticket #close').tap()
      await map.locator('#query').waitFor({state:'visible'})
      console.log(engine.name(), 'Portada, ficha y vuelta al mapa OK')
    }

    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    await page.goto(local('impacthon-rush/index.html'))
    await page.evaluate(() => document.fonts.ready)
    await page.tap('#music')
    await page.tap('#help')
    await page.tap('#action')
    await page.waitForFunction(() => state === 'run')
    await page.tap('nav button:first-child')
    assert.equal(await page.evaluate(() => lane), -1)
    await page.tap('#pause')
    await page.waitForFunction(() => state === 'pause')
    await page.tap('#music')
    await page.tap('#action')
    await page.waitForFunction(() => state === 'run')
    await page.keyboard.press('ArrowRight')
    assert.equal(await page.evaluate(() => lane), 0)
    await page.tap('nav button:nth-child(3)')
    assert(await page.evaluate(() => jump > 0))
    await page.tap('nav button:last-child')
    assert(await page.evaluate(() => roll > 0))

    // Acelera el reloj de simulación. El piloto solo usa cambios de carril.
    const result = await page.evaluate(() => {
      function drive(to) {
        for (let i = 0; i < 4000 && d < to && state === 'run'; i++) {
          let target = sparks.find(([z]) => z > d)
          const bonus = objects.find(([z, l, k]) => z > d && k.length === 1)
          if (bonus && bonus[0] < target?.[0] && bonus[0] - d < 8) target = bonus
          if (target && target[0] - d < 10 && lane !== target[1]) move(target[1] > lane ? 1 : 0)
          tick(0.04)
        }
      }
      play()
      for (let i = 0; i < 1000 && state === 'run'; i++) tick(0.05)
      if (state !== 'lost') throw Error('Sin movimientos debe perder')
      play()
      drive(301)
      const snap = [coins, letters, shield, charge]
      for (let i = 0; i < 800 && state === 'run'; i++) {
        const obstacle = objects.find(([z, l, k]) => z > d && k.length > 1)
        if (obstacle) lane = obstacle[1]
        tick(0.05)
      }
      if (state !== 'lost') throw Error('Se esperaba perder en el segundo tramo')
      $('#action').click()
      if (d !== 300 || JSON.stringify(snap) !== JSON.stringify([coins, letters, shield, charge]))
        throw Error('Punto de control incorrecto')
      menu()
      play()
      drive(900)
      return { d, coins, hp, letters }
    })
    assert.deepEqual(result, { d: 900, coins: 81, hp: 3, letters: 'OSIX' })
    await page.waitForFunction(() => state === 'win')
    const [download] = await Promise.all([page.waitForEvent('download'), page.click('#action')])
    assert.equal(download.suggestedFilename(), 'impacthon.png')
    assert.equal(await download.failure(), null)
    await page.tap('#quit')
    assert(await page.locator('#record').isVisible())
    assert.deepEqual(errors, [])
    console.log(engine.name(), 'OK', result)
  } finally {
    await browser.close()
  }
}
;(async () => {
  for (const engine of [chromium, webkit]) await test(engine)
})().catch((err) => {
  console.error(err)
  process.exitCode = 1
})
