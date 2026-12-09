// One-time setup. Open a new tab with Bonjourr, press F12, go to Console, paste this and press Enter.
// (Chrome may ask you to type "allow pasting" first.) It only adds things, it never deletes:
//   - a pinned link group "widgets" with 16 invisible links, /slot/0 ... /slot/15, used as click areas;
//   - the @import line at the top of Bonjourr's custom CSS.
// To undo: delete the "widgets" group in Bonjourr's settings and remove the @import line.
(async () => {
  const PORT = 7788, SLOTS = 16, GROUP = "widgets"
  const s = chrome.storage.sync, d = await s.get(null), set = {}
  const g = d.linkgroups ?? { on: false, selected: "default", groups: ["default"], pinned: [], synced: [] }
  g.on = true
  if (!g.groups.includes(GROUP)) g.groups.push(GROUP)
  if (!g.pinned.includes(GROUP)) g.pinned.push(GROUP)
  set.linkgroups = g
  const blank = "data:image/gif;base64,R0lGODlhAQABAAAAACw="
  for (let i = 0; i < SLOTS; i++) {
    const id = "linksWidget" + String(i).padStart(2, "0")
    set[id] = { _id: id, parent: GROUP, order: i, title: "slot " + i, url: `http://127.0.0.1:${PORT}/slot/${i}`, icon: { type: "url", value: blank } }
  }
  const line = `@import url("http://127.0.0.1:${PORT}/bonjourr.css");`
  const css = d.css ?? ""
  if (!css.includes(line)) set.css = line + "\n" + css
  set.quicklinks = true
  await s.set(set)
  location.reload()
})()
