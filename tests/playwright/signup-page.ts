import type { Locator, Page } from '@playwright/test';

export type SignupData = {
  username: string;
  email: string;
  password: string;
  confirmation?: string;
};

export class SignupPage {
  readonly heading: Locator;
  readonly username: Locator;
  readonly email: Locator;
  readonly password: Locator;
  readonly confirmation: Locator;
  readonly submitButton: Locator;
  readonly cancelButton: Locator;
  readonly errors: Locator;

  constructor(readonly page: Page) {
    const main = page.getByRole('main');
    this.heading = main.getByRole('heading', { name: 'Sign up', exact: true });
    this.username = main.getByLabel('Username:', { exact: true });
    this.email = main.getByLabel('Email:', { exact: true });
    this.password = main.getByLabel('Password:', { exact: true });
    this.confirmation = main.getByLabel('Password confirmation:', { exact: true });
    this.submitButton = main.getByRole('button', { name: 'Sign Up' });
    this.cancelButton = main.getByRole('button', { name: 'Cancel' });
    this.errors = main.locator('.errorlist li');
  }

  async goto() {
    await this.page.goto('/signup/');
  }

  async fill({ username, email, password, confirmation = password }: SignupData) {
    await this.username.fill(username);
    await this.email.fill(email);
    await this.password.fill(password);
    await this.confirmation.fill(confirmation);
  }

  async submit() {
    await this.submitButton.click();
  }

  /** Turns off the browser's own validation so that Django's validation is reached. */
  async disableBrowserValidation() {
    await this.submitButton.evaluate((button: HTMLButtonElement) => {
      button.form!.noValidate = true;
    });
  }
}

/** Unique data for each call. The prefix makes test accounts easy to find in the admin. */
export function newUser(): SignupData {
  const id = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
  return {
    username: `pw_e2e_${id}`,
    email: `pw_e2e_${id}@example.com`,
    password: 'Kx9!vRtq27Lm',
  };
}
