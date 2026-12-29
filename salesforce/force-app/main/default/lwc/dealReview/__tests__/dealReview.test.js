import { createElement } from 'lwc';
import DealReview from 'c/dealReview';
import start from '@salesforce/apex/DealReviewController.start';
import refresh from '@salesforce/apex/DealReviewController.refresh';
import decide from '@salesforce/apex/DealReviewController.decide';

jest.mock('@salesforce/apex/DealReviewController.start', () => ({ default: jest.fn() }), { virtual: true });
jest.mock('@salesforce/apex/DealReviewController.refresh', () => ({ default: jest.fn() }), { virtual: true });
jest.mock('@salesforce/apex/DealReviewController.decide', () => ({ default: jest.fn() }), { virtual: true });
jest.mock('@salesforce/apex/DealReviewController.retry', () => ({ default: jest.fn() }), { virtual: true });

const WAITING = {
    id: 'abc', status: 'waiting', draft: 'Hello,\nPlease remove the AI clause.', draft_id: 'd1',
    risks: [
        { term: 'fee', label: 'Fee', rating: 'green', why: 'Paid in 30 days.' },
        { term: 'ai', label: 'AI use', rating: 'red', why: 'No limit.', quote: '<b>train AI</b>', ask: 'Remove it.', needs_a_person: true }
    ]
};
const settle = () => new Promise(process.nextTick);

async function show(review) {
    refresh.mockResolvedValue(review);
    const element = createElement('c-deal-review', { is: DealReview });
    element.recordId = 'a01';
    document.body.appendChild(element);
    await settle();
    return element.shadowRoot;
}

afterEach(() => {
    document.body.replaceChildren();
    jest.clearAllMocks();
});

test('a new deal can be started', async () => {
    const root = await show(null);
    start.mockResolvedValue({ id: 'abc', status: 'working' });
    root.querySelector('.start').click();
    await settle();
    expect(start).toHaveBeenCalledWith({ dealId: 'a01' });
    expect(root.querySelector('.working')).not.toBeNull();
    expect(root.querySelector('.approve')).toBeNull();
});

test('the worst risk comes first and contract text is shown as plain text', async () => {
    const root = await show(WAITING);
    const first = root.querySelector('.risk');
    expect(first.textContent).toContain('AI use');
    expect(first.textContent).toContain('qualified person');
    expect(first.querySelector('blockquote').textContent).toBe('<b>train AI</b>');
    expect(first.querySelector('b')).toBeNull();
});

test('approving sends the draft that was on the screen', async () => {
    const root = await show(WAITING);
    decide.mockResolvedValue({ ...WAITING, status: 'saved' });
    root.querySelector('.approve').click();
    await settle();
    expect(decide).toHaveBeenCalledWith({ dealId: 'a01', decision: 'approve', draftId: 'd1', feedback: '' });
    expect(root.querySelector('.saved')).not.toBeNull();
    expect(root.querySelector('.approve')).toBeNull();
});

test('two quick clicks decide only once', async () => {
    const root = await show(WAITING);
    decide.mockReturnValue(new Promise(() => {}));
    root.querySelector('.approve').click();
    root.querySelector('.stop').click();
    await settle();
    expect(decide).toHaveBeenCalledTimes(1);
});

test('an error is shown and the draft stays', async () => {
    const root = await show(WAITING);
    decide.mockRejectedValue({ body: { message: 'Read the latest draft.' } });
    root.querySelector('.approve').click();
    await settle();
    expect(root.querySelector('.error').textContent).toBe('Read the latest draft.');
    expect(root.querySelector('.draft')).not.toBeNull();
});
