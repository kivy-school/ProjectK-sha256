//
//  PatchScreen.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// The patches tab: the tree of patches, and at its right, when it is
/// opened, what the enabled ones come to.
@View
struct PatchScreen {
    let workbench: Workbench

    var body: some View {
        GeometryReader { area in
            HStack(spacing: 0) {
                ScrollView {
                    PatchTree(workbench: workbench)
                        .padding(Theme.pad)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                if workbench.showsSummary {
                    Divider()
                    SummaryPanel(workbench: workbench)
                        .frame(width: Theme.summaryWidth(in: area.size.width))
                        .frame(maxHeight: .infinity)
                        .background(Theme.panel)
                }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}
