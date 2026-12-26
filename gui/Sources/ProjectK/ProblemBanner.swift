//
//  ProblemBanner.swift
//  ProjectK
//

import NucleantUI

/// What went wrong, across the top of the window until it is dismissed.
@View
struct ProblemBanner {
    let message: String
    let dismiss: () -> Void

    var body: some View {
        HStack(alignment: .top, spacing: Theme.gap) {
            Text(message)
                .foregroundStyle(.white)
                .frame(maxWidth: .infinity, alignment: .leading)
            Button(action: dismiss) {
                Text("Dismiss")
                    .bold()
                    .frame(minWidth: 44, minHeight: 28)
            }
            .tint(.white)
        }
        .padding(.horizontal, Theme.pad)
        .padding(.vertical, 8)
        .background(Theme.bad)
    }
}
