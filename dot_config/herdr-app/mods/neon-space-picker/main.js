// Switch space, like tmux's choose-session (ctrl+b s): one row per space, last
// focused first, nothing about their tabs or panes but the tab the space shows.
// Type to filter, ↑/↓ and Enter to go, Esc to leave. Opens on the shown space.
//
// Going to a space lands where you left it: Herdr keeps each space's selected
// tab and each tab's focused pane (view.json), and space.select restores both.
// Picking the space you're on goes to its finished or blocked agent instead.
//
// Looks like neon-picker (the Go to… palette), its sibling.

import { View, div, svg, image } from "gpui-kit";
import { v_flex, h_flex, InputState, Input } from "gpui-base";
import { agents, spaces, panes, run, theme, settings, props, closeOverlay, shared, setShared } from "herdr";

const LABEL = { blocked: "needs you", done: "finished", working: "working" };
const WANTS = { done: 0, blocked: 1 };

// A tab's name as the tmux-bar tab bar shows it: its own if someone named it,
// else its agent's program, else the program of its first pane.
function tabName(tab) {
  if (tab.named) return tab.name;
  const mine = panes().filter((p) => p.tab === tab.id);
  const program = mine.find((p) => p.program?.agent)?.program ?? mine[0]?.program;
  return program?.name ?? "zsh";
}

const MARK = { ansi6: "#22a99a", ansi3: "#e3814f", ansi4: "#5b8def", ansi5: "#8b7cf6", ansi2: "#3fae6a", ansi1: "#d9649a" };

// Space colors, kept by space id in shared "space.colors": a theme
// color name ("ansi6") or a picked #rrggbb. A space seen without one gets
// the theme color fewest spaces use, once; every mod does the same in the
// same order, so they agree, and adding or renaming spaces moves nothing.
const PROJECT_COLORS = ["ansi6", "ansi3", "ansi4", "ansi5", "ansi2", "ansi1"];
function spaceColors() {
  const ids = new Set(spaces().map((p) => p.id));
  const kept = Object.fromEntries(Object.entries(shared("space.colors") ?? {}).filter(([id]) => ids.has(id)));
  let changed = Object.keys(kept).length !== Object.keys(shared("space.colors") ?? {}).length;
  for (const p of spaces()) {
    if (kept[p.id] || p.name === "~") continue;
    const uses = (c) => Object.values(kept).filter((v) => v === c).length;
    kept[p.id] = PROJECT_COLORS.reduce((best, c) => (uses(c) < uses(best) ? c : best));
    changed = true;
  }
  if (changed) setShared("space.colors", kept);
  return kept;
}
function spaceColor(t, p) {
  if (p.name === "~") return t.dim;
  const c = spaceColors()[p.id] ?? PROJECT_COLORS[0];
  return c.startsWith("#") ? c : (MARK[c] ?? t[c]);
}

const ROW = 36;

// The neon sidebars' look (neon-agents, neon-spaces): their font, the deep
// ink behind them, and cyan for focus. Pink is "needs you" in tokyo-neon, so
// it stays for that and nothing else.
const NEON = { ink: "#0d0e16", soft: "#828bb8", cyan: "#2ee6ff", font: "FiraMono Nerd Font" };
const neon = (t) => ({
  ink: t.canvas ?? NEON.ink,
  field: t.input ?? t.background,
  ring: t.ring ?? NEON.cyan,
  selected: t.selected ?? t.hover,
});

export default class SpacePicker extends View {
  init(_props, cx) {
    this.filter = "";
    this.at = null;
    this.scroll = 0;
    this.input = InputState.new({ placeholder: "Go to a space…" });
    this.input.on("change", (_e, cx) => {
      this.filter = this.input.value();
      this.at = 0;
      cx.notify();
    });
    this.input.on("submit", () => this.go(this.rows()[this.at]));
    this.input.focus();
    cx.timer.after(600, () => this.input.focus());
    this.handle = cx.focus_handle();
  }

  close() {
    closeOverlay(props().overlay);
  }

  rows() {
    const f = this.filter.toLowerCase();
    // Last focused first (tmux-bar records when each space was shown);
    // ones it never saw shown keep their sidebar order, after the others.
    const at = shared("space.focused") ?? {};
    return spaces()
      .map((w, i) => ({ w, i, tab: w.tabs.find((tab) => tab.active) ?? w.tabs[0] }))
      .sort((a, b) => (at[b.w.id] ?? -1) - (at[a.w.id] ?? -1) || a.i - b.i)
      .filter(({ w, tab }) => !f || [w.name, w.branch, w.machine, tab && tabName(tab)].join(" ").toLowerCase().includes(f));
  }

  // Picking the space you're on would do nothing, so it goes to the agent
  // there that wants you: finished first, then blocked (the agent picker's
  // order), most recent first. With none, it just closes.
  go(r) {
    if (!r) return;
    this.close();
    if (!r.w.active) return run("space.select", { id: r.w.id });
    const a = agents()
      .filter((a) => a.space === r.w.id && Object.hasOwn(WANTS, a.status))
      .sort((a, b) => WANTS[a.status] - WANTS[b.status] || b.seq - a.seq)[0];
    if (a) run("agent.focus", { terminal: a.address });
  }

  glyph(t, st) {
    if (st === "working") return svg("mods/workspace-chrome/spinner.svg").size(12).flex_none().text_color(t.working).spin(900);
    return div().w(12).flex_none().text_color(t[st] ?? t.dim).child(st === "idle" ? "○" : st ? "●" : "·");
  }

  render() {
    const t = theme();
    const n = neon(t);
    const rows = this.rows();
    // Opens on where you are.
    if (this.at === null) this.at = Math.max(0, rows.findIndex((r) => r.w.active));
    this.at = Math.max(0, Math.min(this.at, rows.length - 1));
    const sel = rows[this.at];

    // Rows at fixed y; scroll only as far as it takes to keep the selection
    // in view (as in neon-picker).
    const total = rows.length * ROW;
    const height = Math.min(320, this.listHeight ?? 320);
    const fixed = total > height;
    const maxScroll = Math.max(0, total - height);
    this.scroll = Math.max(0, Math.min(this.scroll, maxScroll));
    if (sel) {
      const top = this.at * ROW;
      if (top < this.scroll) this.scroll = top;
      if (top + ROW > this.scroll + height) this.scroll = top + ROW - height;
    }
    const place = (el, i) => (fixed ? el.absolute().left(0).right(0).top(i * ROW - this.scroll).h(ROW) : el);
    const visible = (i) => !fixed || ((i + 1) * ROW > this.scroll && i * ROW < this.scroll + height);

    const logos = shared("space.logos") ?? {};
    const row = (r) => {
      const w = r.w;
      const where = [w.machine, w.branch].filter(Boolean).join(" · ");
      const tabs = w.tabs.length > 1 ? `${w.tabs.length} tabs` : "";
      const on = r === sel;
      return h_flex()
        .id(`sp-${w.id}`)
        .mx(4)
        .px(10)
        .h(ROW)
        .flex_none()
        .rounded(7)
        .gap(10)
        .items_center()
        .cursor_pointer()
        // Every row has the bar, clear unless selected, so nothing shifts.
        .border_l(2)
        .border_color(on ? n.ring : "#00000000")
        .when(on, (el) => el.bg(n.selected))
        .when(!on, (el) => el.hover((s) => s.bg(t.hover)))
        .on_click(() => this.go(r))
        .child(this.glyph(t, w.status))
        // Its repo's logo (neon-spaces finds them), else its color and initial.
        .child(logos[w.id] ? image(logos[w.id]).size(18).flex_none().rounded(5) : h_flex().size(18).flex_none().rounded(5).bg(spaceColor(t, w)).items_center().justify_center().text_size(10.5).font_bold().text_color("#ffffff").child([...w.name][0]?.toUpperCase() ?? "?"))
        .child(div().flex_none().text_color(on ? n.ring : t.foreground).when(w.active, (d) => d.font_semibold()).child(w.name))
        .child(div().flex_1().truncate().text_size(11).text_color(t.dim).child(where))
        .child(div().flex_none().text_size(11).text_color(t.dim).truncate().child([r.tab && tabName(r.tab), tabs].filter(Boolean).join("  ")))
        // Always there, empty when quiet, so the tab column lines up on every row.
        .child(div().w(64).flex_none().text_size(11).text_color(t[w.status] ?? t.dim).child(LABEL[w.status] ?? ""));
    };

    const empty = div().px(14).py(12).text_size(12).text_color(t.dim).child("No space matches.");

    return v_flex()
      .id("space-picker")
      .track_focus(this.handle)
      .w_full()
      .min_h(0)
      .p(18)
      .gap(10)
      // Rounded like the frame Herdr draws around the overlay, so the ink
      // doesn't square off its corners.
      .rounded(6)
      .bg(n.ink)
      .font_family(NEON.font)
      .text_size(12.5)
      .on_key_down((e, cx) => {
        const k = e.key;
        if (k === "escape") return this.close();
        if (!rows.length) return;
        if (k === "down") this.at = (this.at + 1) % rows.length;
        else if (k === "up") this.at = (this.at + rows.length - 1) % rows.length;
        else return;
        cx.stop_propagation();
        cx.notify();
      })
      .child(
        h_flex()
          .items_center()
          .child(div().flex_1().text_size(15).font_semibold().text_color(t.foreground).child("Spaces"))
          .child(div().id("space-picker-esc").px(6).py(2).rounded(5).text_size(11).text_color(t.dim).cursor_pointer().hover((s) => s.bg(t.hover).text_color(t.foreground)).on_click(() => this.close()).child("Esc")),
      )
      .child(
        h_flex().h(36).flex_none().px(10).gap(8).items_center().rounded(9).border_1().border_color(n.ring.length === 7 ? `${n.ring}99` : n.ring).bg(n.field)
          .child(svg("mods/workspace-chrome/search.svg").size(15).text_color(n.ring))
          .child(Input.new(this.input).flex_1().h_full().text_size(12.8).text_color(t.foreground)),
      )
      .child(
        rows.length
          ? v_flex()
              .id("sp-list")
              .on_size_change((size, cx) => {
                this.listHeight = size.height / settings().zoom;
                cx.notify();
              })
              .h(Math.min(320, total))
              .min_h(0)
              .mb(6)
              .when(fixed, (el) =>
                el.overflow_hidden().on_scroll_wheel((e, cx) => {
                  this.scroll = Math.max(0, Math.min(this.scroll - e.delta.y, maxScroll));
                  // The selection follows the wheel, so the next frame doesn't scroll back to it.
                  while (this.at < rows.length - 1 && this.at * ROW < this.scroll) this.at++;
                  while (this.at > 0 && (this.at + 1) * ROW > this.scroll + height) this.at--;
                  cx.notify();
                }))
              .children(rows.map((r, i) => (visible(i) ? place(row(r), i) : null)).filter(Boolean))
          : empty,
      );
  }
}
