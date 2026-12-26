//
//  CheckBox.swift
//  ProjectK
//

import NucleantUI

/// A box that is ticked, empty, or crossed by a dash when only a part of
/// what it stands for is on. It only shows: what a press does is its
/// owner's.
@View
struct CheckBox {
    let isOn: Bool
    /// A part of what it stands for is on, and a part is not.
    var isMixed: Bool = false

    /// The box, and the square it is in the middle of: what is pressed.
    static let size = 18.0
    static let target = 28.0

    var body: some View {
        let isFilled = isOn || isMixed
        ZStack {
            RoundedRectangle(cornerRadius: 4)
                .fill(isFilled ? AnyShapeStyle(Theme.accent) : AnyShapeStyle(Theme.box))
            if !isFilled {
                RoundedRectangle(cornerRadius: 4)
                    .stroke(Theme.boxEdge, style: StrokeStyle(lineWidth: 1.5))
            }
            if isOn {
                CheckMark()
                    .stroke(Color.white, style: StrokeStyle(lineWidth: 2, lineCap: .round, lineJoin: .round))
                    .frame(width: 13, height: 13)
            } else if isMixed {
                Rectangle()
                    .fill(Color.white)
                    .frame(width: 9, height: 2)
            }
        }
        .frame(width: Self.size, height: Self.size)
        .frame(width: Self.target, height: Self.target)
    }
}
