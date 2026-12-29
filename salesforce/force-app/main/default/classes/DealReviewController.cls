/** Behind the approval screen. Every query and save respects the user's own permissions. */
public with sharing class DealReviewController {
    @AuraEnabled
    public static ReviewClient.Review start(Id dealId) {
        Brand_Deal__c deal = find(dealId);
        if (String.isNotBlank(deal.Review_Id__c)) {
            throw ReviewClient.failure('This deal already has a review.');
        }
        if (String.isBlank(deal.Sample_Id__c) || String.isBlank(deal.Brand__c) || String.isBlank(deal.Creator__c)) {
            throw ReviewClient.failure('Fill in the brand, the creator and the contract sample first.');
        }
        return run(deal, ReviewClient.start(deal.Sample_Id__c, deal.Brand__c, deal.Creator__c));
    }

    @AuraEnabled
    public static ReviewClient.Review refresh(Id dealId) {
        Brand_Deal__c deal = find(dealId);
        return String.isBlank(deal.Review_Id__c) ? null : run(deal, ReviewClient.get(deal.Review_Id__c));
    }

    /** draftId is the draft the person was looking at, so nobody approves a different one. */
    @AuraEnabled
    public static ReviewClient.Review decide(Id dealId, String decision, String draftId, String feedback) {
        Brand_Deal__c deal = find(dealId);
        return run(deal, ReviewClient.decide(deal.Review_Id__c, decision, draftId, feedback));
    }

    @AuraEnabled
    public static ReviewClient.Review retry(Id dealId) {
        Brand_Deal__c deal = find(dealId);
        return run(deal, ReviewClient.retry(deal.Review_Id__c));
    }

    private static Brand_Deal__c find(Id dealId) {
        List<Brand_Deal__c> deals = [
            SELECT Id, Brand__c, Creator__c, Sample_Id__c, Review_Id__c, Status__c
            FROM Brand_Deal__c WHERE Id = :dealId WITH USER_MODE
        ];
        if (deals.isEmpty()) {
            throw ReviewClient.failure('This deal was not found.');
        }
        return deals[0];
    }

    /** Copy the review into Salesforce. The terms and the reply are kept only after an approval. */
    private static ReviewClient.Review run(Brand_Deal__c deal, ReviewClient.Review review) {
        String status = review.status.capitalize();
        if (deal.Review_Id__c == review.id && deal.Status__c == status) {
            return review;
        }
        Boolean approved = status == 'Saved';
        Brand_Deal__c changed = new Brand_Deal__c(Id = deal.Id, Review_Id__c = review.id, Status__c = status);
        if (approved) {
            changed.Reply__c = review.draft;
        }
        Savepoint clean = Database.setSavepoint();
        try {
            update as user changed;
            if (approved) {
                delete as user [SELECT Id FROM Contract_Term__c WHERE Brand_Deal__c = :deal.Id WITH USER_MODE];
                insert as user terms(deal.Id, review.risks);
            }
        } catch (DmlException error) {
            Database.rollback(clean);
            throw ReviewClient.failure('The review could not be saved: ' + error.getDmlMessage(0));
        }
        return review;
    }

    private static List<Contract_Term__c> terms(Id dealId, List<ReviewClient.Risk> risks) {
        List<Contract_Term__c> terms = new List<Contract_Term__c>();
        for (ReviewClient.Risk risk : risks) {
            terms.add(new Contract_Term__c(
                Brand_Deal__c = dealId, Term__c = risk.label, Rating__c = risk.rating.capitalize(),
                Quote__c = risk.quote, Why__c = risk.why, Ask__c = risk.ask,
                Needs_A_Person__c = risk.needs_a_person == true
            ));
        }
        return terms;
    }
}
