// Draw every different screen of the demo and the website clip once, and note how long each one stays.
// node scripts/demo/render.cjs <folder of playwright-core>
const { chromium } = require(process.argv[2])
const fs = require('fs'), path = require('path'), { pathToFileURL } = require('url')
const OUT = 'runs/demo/frames', FPS = 30
;(async () => {
  fs.rmSync(OUT, { recursive: true, force: true }); fs.mkdirSync(OUT, { recursive: true })
  const D = JSON.parse(fs.readFileSync('data/replay/TIMESTAMP_2024-08-21.json'))
  const b = await chromium.launch({ channel: 'msedge' })
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } })
  await p.goto(pathToFileURL(path.resolve('scripts/demo/stage.html')).href)
  await p.evaluate(d => { D = d }, D)
  const demo = [], n = Math.round(await p.evaluate(() => total) * FPS)
  let last
  for (let f = 0; f < n; f++) {
    const key = await p.evaluate(t => show(t), (f + 0.5) / FPS)
    if (key !== last) {
      await p.evaluate(() => ready())
      await p.screenshot({ path: `${OUT}/d${demo.length}.png` })
      demo.push({ file: `d${demo.length}.png`, frames: 0, scene: await p.evaluate(() => document.querySelector('.scene.on').id) }); last = key
    }
    demo.at(-1).frames++
  }
  const beats = await p.evaluate(() => BEATS.map(b => [b[1], b[2]]))
  await p.setViewportSize({ width: 960, height: 720 })
  const clip = []
  for (let k = 26; k <= 41; k++) {
    await p.evaluate(k => loop(k), k); await p.evaluate(() => ready())
    await p.screenshot({ path: `${OUT}/c${k}.png` })
    clip.push({ file: `c${k}.png`, frames: k < 32 ? 9 : k === 35 ? 45 : k > 32 && k < 36 ? 27 : k === 41 ? 36 : 12 })
  }
  fs.writeFileSync(`${OUT}/list.json`, JSON.stringify({ fps: FPS, demo, clip, beats }))
  console.log(demo.length, 'screens,', n / FPS, 's; clip', clip.reduce((a, c) => a + c.frames, 0) / FPS, 's')
  await b.close()
})()
