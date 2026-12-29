#[cfg(any(target_arch = "wasm32", test))]
use dioxus::prelude::Key;
use dioxus::prelude::KeyboardEvent;
#[cfg(target_arch = "wasm32")]
use ratzilla::{DomBackend, ratatui::Terminal};

#[cfg(any(target_arch = "wasm32", test))]
use crate::cli::{TerminalCommandOutput, TerminalCommandStatus, run_terminal_command};

pub const TERMINAL_MOUNT_ID: &str = "sum-ratzilla-terminal";

#[derive(Default)]
pub struct TerminalDemo {
    #[cfg(target_arch = "wasm32")]
    screen: Option<Terminal<DomBackend>>,
    #[cfg(target_arch = "wasm32")]
    state: TerminalState,
}

#[cfg(not(target_arch = "wasm32"))]
impl TerminalDemo {
    pub fn resize(&mut self) {}
    pub fn keydown(&mut self, _event: KeyboardEvent) {}
}

#[cfg(target_arch = "wasm32")]
impl TerminalDemo {
    // The DOM backend replaces its grid on resize. Keep keyboard focus and
    // command history on the route, and rebuild only the fixed-size viewport.
    pub fn resize(&mut self) {
        match create_screen() {
            Ok(screen) => {
                self.screen = Some(screen);
                self.draw();
            },
            Err(error) => web_sys::console::error_1(&error.into()),
        }
    }

    pub fn keydown(&mut self, event: KeyboardEvent) {
        use dioxus::prelude::{Modifiers, ModifiersInteraction as _};

        if event
            .modifiers()
            .intersects(Modifiers::CONTROL | Modifiers::ALT | Modifiers::META)
            || !self.state.handle_key(event.key())
        {
            return;
        }
        event.prevent_default();
        event.stop_propagation();
        self.draw();
    }

    fn draw(&mut self) {
        if let Some(screen) = &mut self.screen
            && let Err(error) = screen.draw(|frame| render_terminal(frame, &self.state))
        {
            web_sys::console::error_1(&error.to_string().into());
        }
    }
}

#[cfg(target_arch = "wasm32")]
fn create_screen() -> Result<Terminal<DomBackend>, String> {
    use ratzilla::ratatui::backend::Backend as _;
    use ratzilla::ratatui::layout::Rect;
    use ratzilla::ratatui::{TerminalOptions, Viewport};

    let mut backend =
        DomBackend::new_by_id(TERMINAL_MOUNT_ID).map_err(|error| error.to_string())?;
    // Ratzilla measures the mount again when its first draw replaces an
    // existing grid. Use the final dimensions for the fixed viewport.
    backend
        .draw(std::iter::empty())
        .map_err(|error| error.to_string())?;
    let size = backend
        .window_size()
        .map_err(|error| error.to_string())?
        .columns_rows;
    Terminal::with_options(
        backend,
        TerminalOptions {
            viewport: Viewport::Fixed(Rect::new(0, 0, size.width, size.height)),
        },
    )
    .map_err(|error| error.to_string())
}

#[cfg(any(target_arch = "wasm32", test))]
#[derive(Debug)]
struct TerminalState {
    entries: Vec<TerminalEntry>,
    command_history: Vec<String>,
    history_cursor: Option<usize>,
    input: String,
}

#[cfg(any(target_arch = "wasm32", test))]
impl Default for TerminalState {
    fn default() -> Self {
        Self {
            entries: ["help", "[1,2,3]"]
                .into_iter()
                .map(TerminalEntry::run)
                .collect(),
            command_history: vec!["help".to_owned(), "[1,2,3]".to_owned()],
            history_cursor: None,
            input: String::new(),
        }
    }
}

#[cfg(any(target_arch = "wasm32", test))]
impl TerminalState {
    fn handle_key(&mut self, key: Key) -> bool {
        match key {
            Key::Character(text) => {
                self.input.push_str(&text);
                self.history_cursor = None;
            },
            Key::Backspace => {
                self.input.pop();
                self.history_cursor = None;
            },
            Key::Enter => self.submit_input(),
            Key::ArrowUp => self.recall_previous(),
            Key::ArrowDown => self.recall_next(),
            Key::Escape => {
                self.input.clear();
                self.history_cursor = None;
            },
            _ => return false,
        }
        true
    }

    fn submit_input(&mut self) {
        let command = self.input.trim().to_owned();
        if command.is_empty() {
            return;
        }

        self.entries.push(TerminalEntry::run(command.clone()));
        self.command_history.push(command);
        self.history_cursor = None;
        self.input.clear();
    }

    fn recall_previous(&mut self) {
        if self.command_history.is_empty() {
            return;
        }

        let index = match self.history_cursor {
            Some(0) => 0,
            Some(index) => index - 1,
            None => self.command_history.len() - 1,
        };
        self.history_cursor = Some(index);
        self.input = self.command_history[index].clone();
    }

    fn recall_next(&mut self) {
        let Some(index) = self.history_cursor else {
            return;
        };

        if index + 1 >= self.command_history.len() {
            self.history_cursor = None;
            self.input.clear();
        } else {
            let next = index + 1;
            self.history_cursor = Some(next);
            self.input = self.command_history[next].clone();
        }
    }
}

#[cfg(any(target_arch = "wasm32", test))]
#[derive(Debug)]
struct TerminalEntry {
    command: String,
    output: TerminalCommandOutput,
}

#[cfg(any(target_arch = "wasm32", test))]
impl TerminalEntry {
    fn run(command: impl Into<String>) -> Self {
        let command = command.into();
        let output = run_terminal_command(&command);
        Self { command, output }
    }
}

#[cfg(target_arch = "wasm32")]
fn render_terminal(frame: &mut ratzilla::ratatui::Frame<'_>, state: &TerminalState) {
    use ratzilla::ratatui::layout::{Constraint, Layout};
    use ratzilla::ratatui::style::{Color, Modifier, Style};
    use ratzilla::ratatui::text::{Line, Span};
    use ratzilla::ratatui::widgets::{Block, Paragraph, Wrap};

    let prompt_style = Style::default()
        .fg(Color::Cyan)
        .add_modifier(Modifier::BOLD);
    let command_style = Style::default().fg(Color::White);
    let success_style = Style::default().fg(Color::Green);
    let error_style = Style::default().fg(Color::Red);
    let muted_style = Style::default().fg(Color::DarkGray);

    let border = Block::bordered()
        .title("sum-numbers-ai ops")
        .border_style(Color::Green);
    let [history_area, prompt_area] = Layout::vertical([Constraint::Min(0), Constraint::Length(1)])
        .areas(border.inner(frame.area()));
    frame.render_widget(border, frame.area());

    let mut lines = Vec::new();
    for entry in &state.entries {
        lines.push(Line::from(vec![
            Span::styled("$ ", prompt_style),
            Span::styled(entry.command.as_str(), command_style),
        ]));
        let output_style = match entry.output.status {
            TerminalCommandStatus::Success => success_style,
            TerminalCommandStatus::Error => error_style,
        };
        lines.extend(
            entry
                .output
                .lines
                .iter()
                .map(|line| Line::from(Span::styled(line.as_str(), output_style))),
        );
        lines.push(Line::raw(""));
    }
    let start = lines.len().saturating_sub(usize::from(history_area.height));
    let visible = lines.into_iter().skip(start).collect::<Vec<_>>();
    frame.render_widget(
        Paragraph::new(visible).wrap(Wrap { trim: false }),
        history_area,
    );

    // Wrapped output must never push the active command out of view.
    let prompt = Line::from(vec![
        Span::styled("$ ", prompt_style),
        Span::styled(state.input.as_str(), command_style),
        Span::styled(" ", muted_style),
        Span::styled("█", prompt_style),
    ]);
    let offset = prompt
        .width()
        .saturating_sub(usize::from(prompt_area.width));
    frame.render_widget(
        Paragraph::new(prompt).scroll((0, offset as u16)),
        prompt_area,
    );
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn terminal_handles_commands_and_leaves_tab_for_navigation() {
        let mut state = TerminalState::default();
        assert!(state.handle_key(Key::Character("[8,13,21]".into())));
        assert!(!state.handle_key(Key::Tab));
        assert!(state.handle_key(Key::Enter));
        let entry = state.entries.last().expect("submitted command");
        assert_eq!(entry.command, "[8,13,21]");
        assert_eq!(entry.output.status, TerminalCommandStatus::Success);
        assert!(entry.output.lines.iter().any(|line| line == "sum 42"));
        assert!(state.handle_key(Key::ArrowUp));
        assert_eq!(state.input, "[8,13,21]");
    }
}
