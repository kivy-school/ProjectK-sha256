//
//  PatchRow.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// One patch: a checkbox that enables it for the picked Kivy, if it is for
/// that Kivy.
@View
struct PatchRow {
    let workbench: Workbench
    let patch: PatchNode

    var body: some View {
        let workbench = self.workbench
        let name = patch.name
        let offered = workbench.isOffered(patch)
        let isOn = Binding(
            get: { workbench.enabledPatches.contains(name) },
            set: { workbench.setPatches(name, enabled: $0) }
        )
        HStack(spacing: Theme.gap) {
            Toggle(isOn: isOn) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(patch.title)
                    if !patch.description.isEmpty {
                        Text(patch.description)
                            .font(Theme.detail)
                            .foregroundStyle(.secondary)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .toggleStyle(BoxToggleStyle())
            .disabled(!offered)
            Text(note)
                .font(Theme.detail)
                .foregroundStyle(isRefused ? AnyShapeStyle(Theme.bad) : AnyShapeStyle(.tertiary))
                .lineLimit(1)
                .fixedSize()
        }
        .padding(.horizontal, Theme.rowPad)
        .padding(.vertical, 8)
        .frame(maxWidth: .infinity, minHeight: Theme.row, alignment: .leading)
    }

    /// The picked Kivy is known, and this patch is not for it.
    private var isRefused: Bool {
        workbench.kivyVersion != nil && !workbench.isOffered(patch)
    }

    /// The Kivy it is for, as its manifest says it.
    private var note: String {
        guard isRefused, let version = workbench.kivyVersion else { return "Kivy \(patch.kivy)" }
        return "not for Kivy \(version): \(patch.kivy)"
    }
}
