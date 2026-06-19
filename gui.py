from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import (
    FigureCanvasTkAgg, NavigationToolbar2Tk,
)
from matplotlib.figure import Figure

import analytics
import audit_log
import data_cleaner
import data_loader
import db_handler


# ---------- Tab base class --------------------------------------------------

class _DataFrameView(ttk.Frame):

    def __init__(self, master):
        super().__init__(master)
        self.tree = ttk.Treeview(self, show="headings")
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

    def show(self, df, max_rows: int = 500):
        # Clear
        for col in self.tree["columns"]:
            self.tree.heading(col, text="")
        self.tree.delete(*self.tree.get_children())
        if df is None or df.empty:
            return
        cols = list(df.columns.astype(str))
        self.tree["columns"] = cols
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=110, anchor="w", stretch=False)
        for _, row in df.head(max_rows).iterrows():
            self.tree.insert("", "end", values=[str(v) for v in row.tolist()])


# Main app

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Social Media Moderation Analytics Prototype")
        self.geometry("1280x780")
        #        self.minsize(1024, 640)

        self.frames_raw: dict | None = None
        self.frames_clean: dict | None = None
        self.bots_excluded = False
        self.nested: dict | None = None
        self._chart_canvas: FigureCanvasTkAgg | None = None
        self._chart_toolbar: NavigationToolbar2Tk | None = None

        self._build_layout()
        self._refresh_status("Ready. Load CSVs or restore last snapshot.")

        # Restore on startup if snapshot exists
        if data_loader.has_snapshot():
            if messagebox.askyesno(
                "Restore snapshot",
                "A previous JSON snapshot was found. Restore it?"
            ):
                self._restore_snapshot()

    # layout
    def _build_layout(self):
        # Sidebar
        sidebar = ttk.Frame(self, padding=10)
        sidebar.pack(side="left", fill="y")
        ttk.Label(sidebar, text="Operations", font=("TkDefaultFont", 11, "bold")).pack(
            anchor="w", pady=(0, 6)
        )

        self._mk_btn(sidebar, "1. Load CSV folder...", self._on_load_csv)
        self._mk_btn(sidebar, "2. Clean & prepare", self._on_clean)
        self._mk_btn(sidebar, "3. Exclude bots", self._on_exclude_bots)
        self._mk_btn(sidebar, "4. Save JSON snapshot", self._on_save_snapshot)
        self._mk_btn(sidebar, "5. Save to SQL Database", self._on_save_sql)
        self._mk_btn(sidebar, "    Restore snapshot", self._restore_snapshot)
        ttk.Separator(sidebar, orient="horizontal").pack(fill="x", pady=8)

        ttk.Label(sidebar, text="Statistics", font=("TkDefaultFont", 10, "bold")).pack(
            anchor="w"
        )
        self.metric_var = tk.StringVar(value="interactions_per_post")
        ttk.OptionMenu(
            sidebar, self.metric_var, "interactions_per_post",
            "interactions_per_post", "interactions_per_user", "interaction_type",
        ).pack(fill="x", pady=2)
        self._mk_btn(sidebar, "Compute stats", self._on_stats)
        ttk.Separator(sidebar, orient="horizontal").pack(fill="x", pady=8)

        ttk.Label(sidebar, text="Analyses", font=("TkDefaultFont", 10, "bold")).pack(
            anchor="w"
        )
        self._mk_btn(sidebar, "Report patterns (merge)", self._on_report_patterns)
        self._mk_btn(sidebar, "Posts by hour x topic (pivot)", self._on_pivot)
        self._mk_btn(sidebar, "3-way categorical analysis", self._on_three_way)
        self._mk_btn(sidebar, "Correlation viz", self._on_correlation)
        self._mk_btn(sidebar, "3-way heatmap", self._on_three_way_chart)

        # Workspace
        workspace = ttk.Frame(self)
        workspace.pack(side="right", fill="both", expand=True)
        
        # PanedWindow for split layout
        self.paned = ttk.PanedWindow(workspace, orient=tk.VERTICAL)
        self.paned.pack(fill="both", expand=True)
        
        top_pane = ttk.Frame(self.paned)
        bottom_pane = ttk.Frame(self.paned)
        
        self.paned.add(top_pane, weight=2)  # Data Heavy
        self.paned.add(bottom_pane, weight=1)
        
        self.nb_data = ttk.Notebook(top_pane)
        self.nb_data.pack(fill="both", expand=True)
        
        self.nb_results = ttk.Notebook(bottom_pane)
        self.nb_results.pack(fill="both", expand=True)

        # Tabs
        self.tabs: dict[str, _DataFrameView] = {}
        for name in ("Users", "Posts", "Interactions", "Topics"):
            view = _DataFrameView(self.nb_data)
            self.nb_data.add(view, text=name)
            self.tabs[name] = view
            
        result_view = _DataFrameView(self.nb_results)
        self.nb_results.add(result_view, text="Result")
        self.tabs["Result"] = result_view

        # Chart tab
        self.chart_tab = ttk.Frame(self.nb_results)
        self.nb_results.add(self.chart_tab, text="Chart")

        # Audit tab
        audit_frame = ttk.Frame(self.nb_results)
        self.nb_results.add(audit_frame, text="Audit log")
        self.audit_text = tk.Text(audit_frame, wrap="none")
        avsb = ttk.Scrollbar(audit_frame, orient="vertical", command=self.audit_text.yview)
        self.audit_text.configure(yscrollcommand=avsb.set)
        self.audit_text.pack(side="left", fill="both", expand=True)
        avsb.pack(side="right", fill="y")
        refresh_btn = ttk.Button(audit_frame, text="Refresh", command=self._refresh_audit)
        refresh_btn.place(relx=1.0, rely=0.0, anchor="ne", x=-20, y=4)

        # Status bar
        self.status = tk.StringVar()
        ttk.Label(self, textvariable=self.status, anchor="w", relief="sunken").pack(
            side="bottom", fill="x"
        )

    def _mk_btn(self, parent, label, cmd):
        ttk.Button(parent, text=label, command=cmd, width=30).pack(fill="x", pady=2)

    # helpers

    def _refresh_status(self, msg: str):
        self.status.set(msg)
        self._refresh_audit()

    def _refresh_audit(self):
        self.audit_text.delete("1.0", "end")
        self.audit_text.insert("1.0", audit_log.read_all() or "(audit log empty)")
        self.audit_text.see("end")

    def _show_frames(self, frames: dict):
        self.tabs["Users"].show(frames["users"])
        self.tabs["Posts"].show(frames["posts"])
        self.tabs["Interactions"].show(frames["interactions"])
        self.tabs["Topics"].show(frames["topics"])

    def _show_result(self, df, switch_to: bool = True):
        self.tabs["Result"].show(df)
        if switch_to:
            self.nb_results.select(self.tabs["Result"])

    def _show_chart(self, fig: Figure, switch_to: bool = True):
        # Tear down previous
        if self._chart_canvas is not None:
            self._chart_canvas.get_tk_widget().destroy()
            self._chart_canvas = None
        if self._chart_toolbar is not None:
            self._chart_toolbar.destroy()
            self._chart_toolbar = None
        self._chart_canvas = FigureCanvasTkAgg(fig, master=self.chart_tab)
        self._chart_canvas.draw()
        self._chart_canvas.get_tk_widget().pack(fill="both", expand=True)
        self._chart_toolbar = NavigationToolbar2Tk(self._chart_canvas, self.chart_tab)
        self._chart_toolbar.update()
        if switch_to:
            self.nb_results.select(self.chart_tab)

    def _need_cleaned(self) -> bool:
        if self.frames_clean is None:
            messagebox.showwarning("Step missing", "Clean the data first.")
            return False
        return True

    # handlers

    def _on_load_csv(self):
        folder = filedialog.askdirectory(title="Choose folder containing the CSV files")
        if not folder:
            return
        try:
            self.frames_raw = data_loader.load_csvs(folder)
            self.frames_clean = None
            self.bots_excluded = False
            self._show_frames(self.frames_raw)
            self._refresh_status(
                "Loaded raw CSVs. "
                + ", ".join(f"{k}={len(v)}" for k, v in self.frames_raw.items())
            )
        except Exception as exc:
            messagebox.showerror("Load failed", str(exc))

    def _on_clean(self):
        if self.frames_raw is None:
            messagebox.showwarning("Step missing", "Load CSVs first.")
            return
        self.frames_clean = data_cleaner.clean_all(self.frames_raw)
        self.bots_excluded = False
        self._show_frames(self.frames_clean)
        self._refresh_status(
            "Cleaned. text_preview renamed to content_preview, "
            "duplicates and bad timestamps dropped."
        )

    def _on_exclude_bots(self):
        if not self._need_cleaned():
            return
        u, p, i = data_cleaner.exclude_bots(
            self.frames_clean["users"],
            self.frames_clean["posts"],
            self.frames_clean["interactions"],
        )
        self.frames_clean["users"] = u
        self.frames_clean["posts"] = p
        self.frames_clean["interactions"] = i
        self.bots_excluded = True
        self._show_frames(self.frames_clean)
        self._refresh_status(f"Bots excluded. users={len(u)}, posts={len(p)}, inter={len(i)}.")

    def _on_save_snapshot(self):
        if not self._need_cleaned():
            return
        self.nested = data_loader.to_nested(self.frames_clean)
        path = data_loader.save_snapshot(self.nested)
        messagebox.showinfo("Saved", f"JSON snapshot written to:\n{path}")
        self._refresh_status(f"Snapshot saved to {path}.")

    def _on_save_sql(self):
        if not self._need_cleaned():
            return
        try:
            path = db_handler.save_to_sql(self.frames_clean)
            messagebox.showinfo("Saved", f"Database populated at:\n{path}")
            self._refresh_status(f"SQL database saved to {path}.")
        except Exception as exc:
            messagebox.showerror("SQL Save failed", str(exc))

    def _restore_snapshot(self):
        nested = data_loader.load_snapshot()
        if nested is None:
            messagebox.showinfo("No snapshot", "No saved snapshot found.")
            return
        self.nested = nested
        self.frames_clean = data_loader.to_frames(nested)
        self.frames_raw = None
        self._show_frames(self.frames_clean)
        self._refresh_status("Snapshot restored from JSON.")

    def _on_stats(self):
        if not self._need_cleaned():
            return
        try:
            out = analytics.engagement_stats(
                self.frames_clean["interactions"], metric=self.metric_var.get()
            )
            self._show_result(out)
            self._refresh_status(f"Stats computed for {self.metric_var.get()}.")
        except Exception as exc:
            messagebox.showerror("Stats failed", str(exc))

    def _on_report_patterns(self):
        if not self._need_cleaned():
            return
        out = analytics.report_patterns(
            self.frames_clean["posts"],
            self.frames_clean["interactions"],
            self.frames_clean["topics"],
        )
        self._show_result(out)
        self._refresh_status("Report patterns merged by category x moderation level.")

    def _on_pivot(self):
        if not self._need_cleaned():
            return
        out = analytics.pivot_hour_by_topic(
            self.frames_clean["posts"], self.frames_clean["topics"]
        )
        self._show_result(out.reset_index())
        self._refresh_status("Pivot complete: hour x topic.")

    def _on_three_way(self):
        if not self._need_cleaned():
            return
        if not self.bots_excluded:
            messagebox.showwarning(
                "Bots not excluded",
                "Functional requirements specify excluding bots from human-behaviour analysis. "
                "Click 'Exclude bots' first."
            )
            return
        out = analytics.categorical_three_way(
            self.frames_clean["users"],
            self.frames_clean["posts"],
            self.frames_clean["interactions"],
            self.frames_clean["topics"],
        )
        self._show_result(out)
        self._refresh_status("3-way categorical analysis complete.")

    def _on_three_way_chart(self):
        if not self._need_cleaned():
            return
        if not self.bots_excluded:
            messagebox.showwarning("Bots not excluded", "Exclude bots first.")
            return
        out = analytics.categorical_three_way(
            self.frames_clean["users"],
            self.frames_clean["posts"],
            self.frames_clean["interactions"],
            self.frames_clean["topics"],
        )
        fig = analytics.heatmap_three_way(out)
        self._show_chart(fig)
        self._refresh_status("3-way heatmap rendered.")

    def _on_correlation(self):
        if not self._need_cleaned():
            return
        summary, fig = analytics.moderation_vs_reports(
            self.frames_clean["posts"],
            self.frames_clean["interactions"],
            self.frames_clean["topics"],
        )
        self._show_result(summary, switch_to=False)
        self._show_chart(fig)
        self._refresh_status("Moderation-level vs reports correlation rendered.")


def main():
    app = App()
    app.mainloop()

if __name__ == "__main__":
    main()
