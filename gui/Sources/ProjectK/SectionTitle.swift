//
//  SectionTitle.swift
//  ProjectK
//

import NucleantUI

/// The heading of a group of picks or of a result.
@View
struct SectionTitle {
    let title: String
    var detail: String = ""

    var body: some View {
        HStack(spacing: 6) {
            Text(title.uppercased())
                .font(Theme.heading)
                .foregroundStyle(.secondary)
            Spacer()
            if !detail.isEmpty {
                Text(detail)
                    .font(Theme.detail)
                    .foregroundStyle(.tertiary)
            }
        }
    }
}
