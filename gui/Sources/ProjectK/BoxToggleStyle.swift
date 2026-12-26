//
//  BoxToggleStyle.swift
//  ProjectK
//

import NucleantUI

/// A toggle as a box before its label, with an edge that shows on a card.
/// A press on the box or the label toggles it.
struct BoxToggleStyle: ToggleStyle {
    func makeBody(configuration: Configuration) -> some View {
        BoxToggle(configuration: configuration)
    }
}
