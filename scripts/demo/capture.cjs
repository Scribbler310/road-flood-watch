// Screens of the running dashboard for the demo. Austin pictures (/live/) are blocked, so none can be shown or saved.
// node scripts/demo/capture.cjs <folder of playwright-core> runs/demo/app
const { chromium } = require(process.argv[2])
const out = process.argv[3]
;(async () => {
  const b = await chromium.launch({ channel: 'msedge' })
  const p = await b.newPage({ viewport: { width: 1600, height: 780 }, deviceScaleFactor: 1.2 })
  await p.route('**/live/**', r => r.abort())
  await p.goto('http://127.0.0.1:8094/#live')
  await p.waitForSelector('.list li')
  await p.waitForTimeout(2500)
  await p.screenshot({ path: `${out}/live.png` })
  await p.goto('about:blank')
  await p.goto('http://127.0.0.1:8094/#replay')
  await p.waitForSelector('select')
  const id = await p.$$eval('option', o => o.find(x => x.textContent.startsWith('Beach')).value)
  await p.selectOption('select', id)
  await p.waitForFunction(() => document.body.innerText.includes('Beach street, North Carolina'))
  for (let k = 26; k <= 41; k++) {
    await p.$eval('input[type=range]', (e, v) => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(e, v)
      e.dispatchEvent(new Event('input', { bubbles: true }))
    }, k)
    await p.waitForTimeout(120)
    await p.waitForFunction(() => { const i = document.querySelector('.picture img'); return i.complete && i.naturalWidth })
    await p.screenshot({ path: `${out}/replay_${k}.png` })
  }
  await b.close()
})()
