//
//  ActionButton.swift
//  ProjectK
//

import NucleantUI

@View
struct ActionButton {
    let title: String
    let color: Color
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            Text(title)
                .bold()
                .foregroundStyle(.white)
                .frame(maxWidth: .infinity, minHeight: Theme.row)
                .background(color)
                .cornerRadius(Theme.corner)
        }
    }
}
