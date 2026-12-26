//
//  WheelRow.swift
//  ProjectK
//

import NucleantUI

@View
struct WheelRow {
    let name: String
    /// Whether the last build made it.
    let isNew: Bool

    var body: some View {
        HStack(spacing: Theme.gap) {
            Text(name)
                .font(Theme.mono)
                .lineLimit(1)
            Spacer()
            if isNew {
                Text("built now")
                    .font(Theme.detail)
                    .foregroundStyle(Theme.good)
            }
        }
        .padding(.horizontal, 12)
        .frame(height: 26)
    }
}
