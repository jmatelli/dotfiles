// Shows the "Herdr x.y.z is ready" bar above the panes (the neon layout's
// `update` block, drawn by neon-update) while an update waits, and hides it
// otherwise or once dismissed. It lives here because a block that was never
// shown never starts its mod, and this bar is always on screen.
import { updates, run, layout, shared } from "herdr";

const ID = "update";
// What neon-update's × dismissed: the same key as there.
const DISMISSED = "neon-update.dismissed";

function find(node, id) {
  if (node?.id === id) return node;
  for (const child of node?.children ?? []) {
    const found = find(child, id);
    if (found) return found;
  }
  return null;
}

// What's waiting, as neon-update's pending() keys it (keep the two in step):
// the app's update, and herdr-core's unless a package manager owns it or it's
// updating now. Null when nothing is.
function pendingKey() {
  const u = updates();
  const app = u?.app?.ready ?? null;
  const c = u?.core;
  const core = c?.ready && !c.updating && !c.managed ? c.ready : null;
  return [app && `app:${app}`, core && `core:${core}`].filter(Boolean).join(" ") || null;
}

// Only runs a command when the block's state is wrong, so it's cheap to call
// often.
export function syncUpdateBar() {
  const node = find(layout(), ID);
  if (!node) return;
  const key = pendingKey();
  const want = Boolean(key) && shared(DISMISSED) !== key;
  if (want === Boolean(node.hidden)) run(want ? "layout.show" : "layout.hide", { id: ID });
}
