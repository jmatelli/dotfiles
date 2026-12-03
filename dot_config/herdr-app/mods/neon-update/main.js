// "Herdr x.y.z is ready" for the neon layout, as a bar above the panes
// (layouts/modify_neon.json: the `update` block, first in the work column).
// Herdr's own notice sits small in the bottom corner, where it's easy to
// miss over the status bar; this one is a transparent strip across the top:
//
//   Herdr 0.1.19 is ready                    ( Restart )  What changed  ×
//
// The same updates as Herdr's pill (src/window.rs, update_label): the app's,
// and herdr-core's unless a package manager owns it or it's updating now.
//
// - App ready (core or not): Restart runs app.update (terminals keep running;
//   the first start after an app update also updates the core), What changed
//   opens the release notes (app.whats_new).
// - Core only: Update runs app.update_core (terminals keep running), Open
//   Updates opens Settings › Updates.
//
// × hides it until something newer is ready: what was dismissed is kept in
// shared "neon-update.dismissed" as the key pending() gives.
//
// The block is hidden in the layout file and shown only while there's
// something to say. A block that was never shown never starts its mod, so
// tmux-bar (always on screen) shows or hides it from its clock
// (tmux-bar/update-bar.js). Shown/hidden is a click: Herdr keeps it in
// layouts/.state/, not in the layout file.
import { View, div } from "gpui-kit";
import { h_flex } from "gpui-base";
import { updates, run, shared, setShared } from "herdr";

// Also read by tmux-bar/update-bar.js.
const DISMISSED = "neon-update.dismissed";

// tmux-bar's palette (tokyo-neon).
const C = {
  ink: "#0d0e16",
  fg: "#c0caf5",
  dim: "#565f89",
  pink: "#ff007c",
};
const FONT = "FiraMono Nerd Font";

// What's waiting, unless it was dismissed: { app, core, key } (app and core
// are versions or null), or null. Kept in step with tmux-bar/update-bar.js.
function pending() {
  const u = updates();
  const app = u?.app?.ready ?? null;
  const c = u?.core;
  const core = c?.ready && !c.updating && !c.managed ? c.ready : null;
  if (!app && !core) return null;
  const key = [app && `app:${app}`, core && `core:${core}`].filter(Boolean).join(" ");
  return shared(DISMISSED) === key ? null : { app, core, key };
}

// `ready` may be a bare version ("0.1.19") or carry the name ("Herdr 0.1.19").
const named = (name, v) => (v.toLowerCase().startsWith(name.toLowerCase()) ? v : `${name} ${v}`);

function label({ app, core }) {
  if (app && core) return `${named("Herdr", app)} and ${named("herdr-core", core)} are ready`;
  return `${app ? named("Herdr", app) : named("herdr-core", core)} is ready`;
}

// A click on a control shouldn't also start a window drag (the block has
// window_drag).
const stop = (el) => el.on_mouse_down("left", (_e, cx) => cx.stop_propagation());

export default class NeonUpdate extends View {
  render() {
    const p = pending();
    // px(10): the text lines up with the terminals' own padding inside the
    // pane below (work-body's padding is 8, the pane border 1).
    return h_flex().size_full().min_w(0).px(10).pt(8).gap(12).items_center()
      .font_family(FONT).text_size(12.5).text_color(C.fg)
      .when(Boolean(p), (el) => el
        .child(div().flex_none().font_weight(700).child(label(p)))
        .child(div().flex_1())
        .child(stop(h_flex().id("restart").h(20).px(10).flex_none().items_center().rounded_full()
          .bg(C.pink).text_color(C.ink).font_weight(700).cursor_pointer()
          .hover((s) => s.opacity(0.85))
          .on_click(() => run(p.app ? "app.update" : "app.update_core"))
          .child(p.app ? "Restart" : "Update")))
        .child(stop(div().id("notes").flex_none().text_color(C.pink).cursor_pointer()
          .hover((s) => s.underline())
          .on_click(() => (p.app ? run("app.whats_new") : run("app.settings", { section: "updates" })))
          .child(p.app ? "What changed" : "Open Updates")))
        .child(stop(div().id("dismiss").flex_none().px(4).text_color(C.dim).cursor_pointer()
          .hover((s) => s.text_color(C.fg))
          .on_click((_e, cx) => { setShared(DISMISSED, p.key); run("layout.hide", { id: "update" }); cx.notify(); })
          .child("×"))));
  }
}
