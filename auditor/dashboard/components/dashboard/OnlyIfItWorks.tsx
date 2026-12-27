"use client";

import { Component, type ReactNode } from "react";

/** Shows `instead` when `children` can't load or draw, so that one broken part doesn't take the whole page down. */
export default class OnlyIfItWorks extends Component<{ children: ReactNode; instead: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    return this.state.failed ? this.props.instead : this.props.children;
  }
}
