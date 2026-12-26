//
//  PatchGroupStyle.swift
//  ProjectK
//

import NucleantUI

/// How a group of patches opens and closes: a row as high as a patch's,
/// with a chevron before the label, and what is under it set in by the
/// chevron, so its checkboxes stand under the group's.
struct PatchGroupStyle: DisclosureGroupStyle {
    func makeBody(configuration: Configuration) -> some View {
        PatchGroupBody(configuration: configuration)
    }
}
