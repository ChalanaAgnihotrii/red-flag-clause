import { LightningElement, api } from 'lwc';
import start from '@salesforce/apex/DealReviewController.start';
import refresh from '@salesforce/apex/DealReviewController.refresh';
import decide from '@salesforce/apex/DealReviewController.decide';
import retry from '@salesforce/apex/DealReviewController.retry';

const BADGES = { red: 'slds-theme_error', amber: 'slds-theme_warning', green: 'slds-theme_success', unclear: '' };
const ORDER = ['red', 'unclear', 'amber', 'green'];

export default class DealReview extends LightningElement {
    @api recordId;
    review = null;
    loaded = false;
    busy = false;
    error = '';
    feedback = '';

    connectedCallback() {
        this.handleRefresh();
    }

    get isNew() { return this.loaded && !this.review; }
    get isWorking() { return this.review?.status === 'working'; }
    get isWaiting() { return this.review?.status === 'waiting'; }
    get isSaved() { return this.review?.status === 'saved'; }
    get isStopped() { return this.review?.status === 'stopped'; }
    get isFailed() { return this.review?.status === 'failed'; }
    get hasDraft() { return Boolean(this.review?.draft); }
    get hasRisks() { return this.risks.length > 0; }

    get risks() {
        return [...(this.review?.risks || [])]
            .sort((a, b) => ORDER.indexOf(a.rating) - ORDER.indexOf(b.rating))
            .map((risk) => ({ ...risk, badge: BADGES[risk.rating] }));
    }

    handleRefresh() { return this.run(() => refresh({ dealId: this.recordId })); }
    handleStart() { return this.run(() => start({ dealId: this.recordId })); }
    handleRetry() { return this.run(() => retry({ dealId: this.recordId })); }
    handleFeedback(event) { this.feedback = event.detail.value; }

    handleDecision(event) {
        const decision = event.target.dataset.decision;
        return this.run(async () => {
            const review = await decide({
                dealId: this.recordId, decision, draftId: this.review.draft_id, feedback: this.feedback
            });
            this.feedback = '';
            return review;
        });
    }

    async run(work) {
        if (this.busy) {
            return;
        }
        this.busy = true;
        this.error = '';
        try {
            this.review = await work();
            this.loaded = true;
        } catch (error) {
            this.error = error?.body?.message || 'Something went wrong. Try again.';
        } finally {
            this.busy = false;
        }
    }
}
