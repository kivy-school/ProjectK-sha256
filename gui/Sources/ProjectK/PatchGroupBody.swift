//
//  PatchGroupBody.swift
//  ProjectK
//

import NucleantUI

/// `PatchGroupStyle`'s body.
@View
struct PatchGroupBody {
    let configuration: DisclosureGroupStyleConfiguration

    var body: some View {
        let isExpanded = configuration.isExpanded
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: Theme.chevronGap) {
                Text("›")
                    .font(.system(size: 15, weight: .semibold))
                    .foregroundStyle(.secondary)
                    .rotationEffect(.degrees(isExpanded ? 90 : 0))
                    .frame(width: Theme.chevron)
                configuration.label
            }
            .padding(.horizontal, Theme.rowPad)
            .padding(.vertical, 8)
            .frame(maxWidth: .infinity, minHeight: Theme.row, alignment: .leading)
            // The whole row opens and closes it, but for the checkbox.
            .contentShape(Rectangle())
            .onTapGesture { configuration.isExpanded = !isExpanded }
            if isExpanded {
                configuration.content
                    .padding(.leading, Theme.indent)
            }
        }
    }
}
