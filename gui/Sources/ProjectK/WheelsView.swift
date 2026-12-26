//
//  WheelsView.swift
//  ProjectK
//

import NucleantUI

/// The wheels in the project's wheelhouse, those the last build made marked.
@View
struct WheelsView {
    let wheelhouse: String
    let wheels: [String]
    let built: [String]

    /// How many wheels show before the list scrolls, and a row's height.
    private static let shown = 4
    private static let rowHeight = 26.0

    var body: some View {
        VStack(alignment: .leading, spacing: Theme.gap) {
            SectionTitle(title: "Wheelhouse", detail: wheelhouse)
            if wheels.isEmpty {
                Text("No wheel yet.")
                    .foregroundStyle(.secondary)
            } else {
                ScrollView {
                    VStack(alignment: .leading, spacing: 0) {
                        ForEach(wheels, id: \.self) { wheel in
                            WheelRow(name: wheel, isNew: built.contains(wheel))
                        }
                    }
                    .padding(.vertical, 4)
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                .frame(height: Double(min(wheels.count, Self.shown)) * Self.rowHeight + 8)
                .background(Theme.card)
                .cornerRadius(Theme.corner)
            }
        }
    }
}
