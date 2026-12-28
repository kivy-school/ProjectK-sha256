//
//  PatchExportView.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The button that has the server write the merged patch into the project,
/// where PyPatcher patches Kivy with it without this app, and where it goes.
@View
struct PatchExportView {
    let workbench: Workbench

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Button(action: export) {
                Text(workbench.isExporting ? "Exporting…" : "Export patch")
                    .bold()
                    .frame(maxWidth: .infinity, minHeight: 36)
                    .background(Theme.card)
                    .cornerRadius(Theme.corner)
            }
            .disabled(!workbench.canExport)
            if workbench.isExported {
                Text("Exported to \(workbench.exportFolderInProject).")
                    .font(Theme.detail)
                    .foregroundStyle(Theme.good)
            } else {
                Text("Into \(workbench.exportFolderInProject), for PyPatcher.")
                    .font(Theme.detail)
                    .foregroundStyle(.secondary)
            }
        }
    }

    private func export() {
        let workbench = self.workbench
        Task { await workbench.exportPatch() }
    }
}
