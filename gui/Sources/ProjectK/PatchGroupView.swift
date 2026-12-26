//
//  PatchGroupView.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// A group of patches: a kind of them. It opens and closes over what is
/// under it, patches and groups alike.
@View
struct PatchGroupView {
    let workbench: Workbench
    let group: PatchNode

    @State private var isExpanded = true

    var body: some View {
        let workbench = self.workbench
        let children = group.children
        DisclosureGroup(isExpanded: $isExpanded) {
            VStack(alignment: .leading, spacing: 0) {
                ForEach(children) { child in
                    PatchNodeView(workbench: workbench, node: child)
                }
            }
        } label: {
            PatchGroupLabel(workbench: workbench, group: group)
        }
    }
}
