//
//  PatchTree.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The tree of patches: each of its top folders a card, a group of patches
/// one that opens and closes over what is under it.
@View
struct PatchTree {
    let workbench: Workbench

    var body: some View {
        VStack(alignment: .leading, spacing: Theme.gap) {
            SectionTitle(title: "Patches", detail: detail)
            if workbench.tree.isEmpty {
                Text(workbench.isLoaded ? "There are no patches." : "…")
                    .foregroundStyle(.secondary)
            }
            ForEach(workbench.tree) { node in
                PatchNodeView(workbench: workbench, node: node)
                    // A patch that is in no group stands where a group's
                    // checkbox does, past the chevron.
                    .padding(.leading, node.isGroup ? 0 : Theme.indent)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Theme.card)
                    .cornerRadius(Theme.corner)
            }
        }
        .disclosureGroupStyle(PatchGroupStyle())
    }

    /// How many of the patches for the picked Kivy are enabled.
    private var detail: String {
        guard let version = workbench.kivyVersion else { return "" }
        return "\(workbench.enabledPatches.count) of \(workbench.offeredPatches.count) for Kivy \(version) enabled"
    }
}
