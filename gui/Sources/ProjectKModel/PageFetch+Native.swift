//
//  PageFetch+Native.swift
//  ProjectK
//
//  Everywhere but the browser: the app is made to run in the page the
//  `projectk` command serves, and has no server to call from a window of
//  its own. It says so instead of showing nothing.
//

#if !os(WASI)
func fetchFromPage(_ request: ServerRequest) async throws -> ServerResponse {
    throw ServerError.unsupported(
        "ProjectK's GUI runs in the page the projectk command opens; from here there is no server to call."
    )
}
#endif
